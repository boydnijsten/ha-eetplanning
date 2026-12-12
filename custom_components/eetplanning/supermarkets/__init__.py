"""Built-in providers. Only load a provider on explicit, enabled lookups."""
import asyncio
from collections import OrderedDict
from copy import deepcopy
from importlib import import_module
from secrets import token_urlsafe
from time import monotonic
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

PROVIDERS = {"jumbo": ("Jumbo", ("www.jumbo.com", "jumbo.com"))}
PACK = {"unit", "package_size", "package_unit", "comparison_size", "comparison_unit"}
MAX_BYTES = 3 * 1024 * 1024


def catalog(data):
    enabled = data.get("enabled_supermarkets", [])
    return {key: {"name": name, "enabled": key in enabled, "capabilities": ["lookup_product"]}
            for key, (name, _) in PROVIDERS.items()}


def configure(data, provider, enabled):
    if not isinstance(provider, str) or provider not in PROVIDERS or type(enabled) is not bool:
        raise ValueError("Kies een bekende supermarkt en geef enabled als true of false.")
    updated = deepcopy(data)
    active = set(data.get("enabled_supermarkets", []))
    if enabled:
        active.add(provider)
    else:
        active.discard(provider)
    updated["enabled_supermarkets"] = sorted(active)
    return updated


def resolve(url, expected=None):
    if not isinstance(url, str) or not 1 <= len(url) <= 2048 or any(
        c.isspace() or ord(c) < 32 or c == "\\" for c in url
    ):
        raise ValueError("Geef een geldige productlink op.")
    parts = urlsplit(url)
    for key, (_, hosts) in PROVIDERS.items():
        if parts.scheme == "https" and parts.netloc.lower() in hosts and expected in (None, key):
            return key, "https://" + hosts[0] + parts.path
    raise ValueError("Alleen HTTPS-productlinks van een ondersteunde supermarkt zijn toegestaan.")


async def fetch(session, plugin, provider, url, *, timeout=None):
    """Validate every hop before issuing a bounded GET. Never follow a replacement SKU."""
    sku = plugin.product_key(url)
    headers = {"Accept": "text/html,application/xhtml+xml", "Accept-Language": "nl-NL,nl;q=0.9"}
    async with asyncio.timeout(timeout.total if timeout else 16):
        for _ in range(4):
            async with session.get(url, allow_redirects=False, headers=headers, timeout=timeout) as response:
                if response.status in (301, 302, 303, 307, 308):
                    location = response.headers.get("Location")
                    if not location:
                        break
                    _, url = resolve(urljoin(url, location), provider)
                    if plugin.product_key(url) != sku:
                        raise ValueError("De link verwijst naar een ander artikelnummer. Controleer het product.")
                    continue
                if response.status != 200:
                    raise ValueError(f"Productpagina niet beschikbaar (HTTP {response.status}).")
                if response.content_type not in ("text/html", "application/xhtml+xml"):
                    raise ValueError("De supermarkt gaf geen HTML-productpagina terug.")
                page = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    page.extend(chunk)
                    if len(page) > MAX_BYTES:
                        raise ValueError("De productpagina is te groot.")
                return page.decode("utf-8", errors="replace"), url
    raise ValueError("De productpagina verwijst te vaak door.")


def _identity(plugin, provider, url):
    try:
        return plugin.product_key(resolve(url, provider)[1])
    except ValueError:
        return None


def _proposal(data, plugin, provider, fields, target):
    """Recomputed under the storage lock on confirmation."""
    if not catalog(data)[provider]["enabled"]:
        raise ValueError("Schakel de supermarkt eerst in bij Instellingen.")
    products = data["products"]
    current = products.get(target, {})
    if target is not None and not current:
        raise ValueError("Het gekozen product bestaat niet meer.")
    sku = plugin.product_key(fields["product_url"])
    if current.get("product_url") and _identity(plugin, provider, current["product_url"]) != sku:
        raise ValueError("Het artikelnummer wijkt af van de opgeslagen productlink.")
    if current.get("ean") and fields.get("ean") and current["ean"] != fields["ean"]:
        raise ValueError("De EAN wijkt af. Controleer de verpakking en de productlink.")
    matches = []
    for key, other in products.items():
        if key == target:
            continue
        if ((fields.get("ean") and fields["ean"] == other.get("ean"))
                or _identity(plugin, provider, other.get("product_url")) == sku
                or fields["name"].casefold() == other["name"].casefold()):
            matches.append({"product_id": key, "name": other["name"]})
    changes = {k: v for k, v in fields.items() if current.get(k) in (None, "")}
    if any(current.get(k) not in (None, "") for k in PACK):
        changes = {k: v for k, v in changes.items() if k not in PACK}
    return {"supermarket": provider, "sku": sku, "product_id": target, "product": fields,
            "changes": changes if not matches else {}, "matches": matches}


class Supermarkets:
    """Short-lived previews scoped to one HA config entry. No remote request while saving."""

    def __init__(self):
        self._previews = OrderedDict()
        self._requests = asyncio.Semaphore(2)

    def forget(self, token):
        self._previews.pop(token, None)

    async def lookup(self, data, session, product_url=None, product_id=None, *, timeout=None):
        if product_id is not None and (not isinstance(product_id, str) or product_id not in data["products"]):
            raise ValueError("Onbekend product.")
        if product_url is None and product_id:
            product_url = data["products"][product_id].get("product_url")
        provider, url = resolve(product_url)
        if not catalog(data)[provider]["enabled"]:
            raise ValueError("Schakel de supermarkt eerst in bij Instellingen.")
        plugin = await asyncio.to_thread(import_module, "." + provider, __name__)
        async with self._requests:
            page, url = await fetch(session, plugin, provider, url, timeout=timeout)
            fields = await asyncio.to_thread(plugin.parse, page, url)
        result = _proposal(data, plugin, provider, fields, product_id)
        if result["changes"]:
            token = token_urlsafe(24)
            while len(self._previews) >= 100:
                self._previews.popitem(last=False)
            self._previews[token] = (monotonic() + 600, plugin, deepcopy(result),
                                     deepcopy(data["products"].get(product_id)))
            result["preview_id"] = token
        return result

    def apply(self, data, payload, refresh, change, today):
        token = payload.get("preview_id")
        preview = self._previews.get(token) if isinstance(token, str) else None
        if preview is None or preview[0] <= monotonic():
            raise ValueError("Voorstel verlopen. Haal de gegevens opnieuw op.")
        _, plugin, result, original = preview
        target = result["product_id"]
        if refresh != (target is not None) or (refresh and payload.get("product_id") != target):
            raise ValueError("Dit voorstel hoort bij een andere bewerking of een ander product.")
        if original != data["products"].get(target) or result != _proposal(
            data, plugin, result["supermarket"], result["product"], target
        ):
            raise ValueError("De bibliotheek is gewijzigd. Haal de gegevens opnieuw op.")
        fields = result["changes"].copy()
        if not payload.get("include_price", False):
            fields.pop("package_price", None)
        if not fields:
            raise ValueError("Geen ontbrekende gegevens geselecteerd.")
        product_id = target or "product-" + uuid4().hex
        if not refresh and payload.get("category_id"):
            fields["category_id"] = payload["category_id"]
        updated = change(data, "upsert_product", {"product_id": product_id, **fields}, today)
        return updated, {"product_id": product_id, "applied": list(fields)}
