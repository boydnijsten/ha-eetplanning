const EETPLANNING_CARD_VERSION = "0.5.1-beta.1";
const RECIPE_RATING_FILTERS=[["","Alle beoordelingen"],["5","5 sterren"],["4","4+ sterren"],["3","3+ sterren"],["2","2+ sterren"],["1","1+ sterren"],["unrated","Nog niet beoordeeld"]];
function recipeRatingMatches(rating,filter){
  if(!filter)return true;
  if(filter==="unrated")return rating==null||rating==="";
  if(rating==null||rating==="")return false;
  const score=Number(rating),minimum=Number(filter);
  return Number.isInteger(score)&&score>=1&&score<=5&&Number.isInteger(minimum)&&minimum>=1&&minimum<=5&&score>=minimum;
}
const DEFAULT_STORAGE_LOCATIONS=["Kelder","Keuken","Koelkast","Vriezer"];
// Central storage locations from the dashboard view; the default list only covers an older backend.
// Meal registration stands out from the central time; without a time it always does.
function registrationStart(time){const m=/^([01][0-9]|2[0-3]):([0-5][0-9])$/.exec(time||"");return m?Number(m[1])*60+Number(m[2]):null;}
function registrationDue(time,now=new Date()){const start=registrationStart(time);return start===null||now.getHours()*60+now.getMinutes()>=start;}
function storageLocations(attrs){return Array.isArray(attrs?.storage_locations)?attrs.storage_locations:DEFAULT_STORAGE_LOCATIONS;}
const STOCK_UNITS = ["stuk","fles","blik","pot","zak","pak","pakje","bakje","rol","doos","bol","tablet","verpakking","kg","g","liter","ml"];
const PACK_UNITS = ["stuk","fles","blik","pot","zak","pak","rol","doos","verpakking","sixpack","multipack","tray","krat","bundel"];
const COMPARISON_UNITS = ["stuk","kg","liter"];
const PHYSICAL_UNITS = {kg:["kg",1],g:["kg",0.001],liter:["liter",1],ml:["liter",0.001]};
const COUNT_UNITS = STOCK_UNITS.filter(u=>!PHYSICAL_UNITS[u]);
const UNIT_PLURALS = {stuk:"stuks",fles:"flessen",blik:"blikken",pot:"potten",zak:"zakken",pak:"pakken",rol:"rollen",doos:"dozen",verpakking:"verpakkingen",sixpack:"sixpacks",multipack:"multipacks",tray:"trays",krat:"kratten",bundel:"bundels"};
const STOCK_DISPLAY = {stock:"Voorraadeenheid",packages:"Verpakkingen (equivalent)",portions:"Hele porties",comparison:"Gewicht / inhoud"};
const STOCK_KIND = {weight:"Gewicht",volume:"Volume",content:"Aantal met inhoud",count:"Aantal"};
const stockFmt=(n,d=3)=>Number(n).toLocaleString("nl-NL",{maximumFractionDigits:d,useGrouping:false});
const unitLabel=(u,n)=>Number(n)===1?u:(UNIT_PLURALS[u]||u);
function stockDisplay(record) {
  const q=record.quantity,unit=record.unit||"stuk",pack=record.package_size??1,portion=record.portion_size,comp=record.comparison_unit||unit, factor=record.comparison_size??1;
  if(q==null)return {value:"?",unit:"Nog tellen",detail:"",details:[]};
  const items=[{mode:"stock",n:q,u:unitLabel(unit,q)}];
  if(pack>0&&(pack!==1||record.package_unit!==unit)) {
    const n=q/pack;items.push({mode:"packages",n,u:unitLabel(record.package_unit||"verpakking",n)+" eq."});
  }
  if(portion>0) {
    const n=record.portions_available??Math.floor(q/portion+1e-10);items.push({mode:"portions",n,u:n===1?"portie":"porties"});
  }
  if(comp!==unit||factor!==1) {
    const n=record.comparison_quantity??q*factor;items.push({mode:"comparison",n,u:unitLabel(comp,n)});
  }
  const main=items.find(i=>i.mode===record.display_mode)||items[0];
  const rest=items.filter(i=>i!==main).sort((a,b)=>a.mode==="stock"?-1:b.mode==="stock"?1:0);
  // Do not display the same physical quantity twice (e.g. 1200 g and 1.2 kg).
  const physical=PHYSICAL_UNITS[unit];
  const visible=rest.filter(i=>!(physical&&i.mode==="comparison"&&items.some(x=>x.mode==="stock"))&&!(physical&&main.mode==="comparison"&&i.mode==="stock"));
  const details=visible.map(i=>stockFmt(i.n,i.mode==="packages"?2:3)+" "+i.u);
  return {value:stockFmt(main.n,main.mode==="packages"?2:3),unit:main.u,detail:details.join(" · "),details};
}
function stockPackageLabel(e) {
  const type=e.package_unit||"verpakking";
  if(e.unit==="g"||e.unit==="kg")return "Gewicht per "+type+" ("+e.unit+")";
  if(e.unit==="ml"||e.unit==="liter")return "Inhoud per "+type+" ("+e.unit+")";
  const plural=UNIT_PLURALS[e.unit];
  return plural?plural.charAt(0).toUpperCase()+plural.slice(1)+" per "+type:"Hoeveelheid per "+type+" ("+e.unit+")";
}
const EETPLANNING_RATING_LABELS = [
  "", "Niet meer maken", "Viel tegen", "Prima voor de afwisseling",
  "Zeker vaker eten", "Absolute favoriet"
];
const EETPLANNING_CATEGORIES={
  "Alle":["view-grid","#78909c"],"Droge voorraad":["pasta","#bc8b38"],
  "Potten & blikken":["food-variant","#68945b"],"Sauzen & kruiden":["bottle-tonic-outline","#ba765c"],
  "Diepvries":["snowflake","#5596c6"],"Dranken":["cup-water","#5b9eaa"],
  "Snacks":["cookie-outline","#b88b48"],"Huishouden":["home-outline","#8b7ab8"],
  "Baby":["baby-bottle-outline","#c47fa5"],"Vers":["carrot","#619b72"],
  "Overig":["dots-horizontal","#8b939c"],"Overige favorieten":["star-outline","#8b939c"],
  "Ontbijt & beleg":["bread-slice-outline","#b8839e"],"Pasta & rijst":["pasta","#bc8b38"],
  "Maaltijdpakketten":["package-variant-closed","#ba765c"],"Soep":["bowl-mix-outline","#ba765c"],
  "Potgroenten":["food-variant","#68945b"],"Tafelzuur":["food-variant","#68945b"],
  "Bouillon & kruiden":["shaker-outline","#ba765c"],"Sauzen":["bottle-tonic-outline","#ba765c"],
  "Afwas":["dishwasher","#67999a"],"Papierwaren":["paper-roll-outline","#b68862"]
};
const CATEGORY_RANKS=[
  ["Ontbijt & beleg","Brood & beleg","Ontbijt"],
  ["Vers","Groente & fruit","Aardappelen","Koeling","Zuivel","Vlees & vis"],
  ["Pasta & rijst","Droge voorraad","Pasta","Rijst"],
  ["Maaltijdpakketten","Maaltijden"],
  ["Potgroenten","Potten & blikken","Tafelzuur","Soep","Conserven"],
  ["Bouillon & kruiden","Sauzen & kruiden","Sauzen","Kruiden","Bakproducten"],
  ["Diepvries"],
  ["Snacks","Snoep","Koek"],
  ["Dranken"],
  ["Afwas","Schoonmaak","Huishouden"],
  ["Papierwaren","Verzorging","Baby","Huisdieren"],
  ["Overig","Overige favorieten"]
];
const CATEGORY_LABELS={
  "Maaltijdpakketten":"Maaltijd-\npakketten","Bouillon & kruiden":"Bouillon &\nkruiden",
  "Ontbijt & beleg":"Ontbijt &\nbeleg","Papierwaren":"Papier-\nwaren",
  "Droge voorraad":"Droge\nvoorraad","Potten & blikken":"Potten &\nblikken",
  "Sauzen & kruiden":"Sauzen &\nkruiden","Overige favorieten":"Overige\nfavorieten",
  "Pasta & rijst":"Pasta &\nrijst"
};
function eetplanningCategoryMeta(name){
  if(Object.prototype.hasOwnProperty.call(EETPLANNING_CATEGORIES,name))return EETPLANNING_CATEGORIES[name];
  const colors=["#78909c","#67999a","#b68862","#9b83b9","#7c9f69","#b8839e"];
  let hash=0;for(const c of name)hash=(hash*31+c.charCodeAt(0))>>>0;
  return ["tag-outline",colors[hash%colors.length]];
}
function categoryOrder(name) {
  const key=name.trim().toLocaleLowerCase("nl");
  for(let i=0;i<CATEGORY_RANKS.length;i++){
    const index=CATEGORY_RANKS[i].findIndex(x=>x.toLocaleLowerCase("nl")===key);
    if(index>=0)return i*100+index;
  }
  return 1050; // Custom categories after recognized household groups, before Other.
}
function cellarSeconds(value,fallback,max){
  return typeof value==="number"&&Number.isInteger(value)&&value>=0&&value<=max?value:fallback;
}
function effectiveCellarSettings(config={},preferences={}){
  const entity=config?.cellar_door_entity??preferences?.entity_id??"";
  const userId=config?.cellar_user_id??preferences?.user_id??"";
  const userName=config?.cellar_user_name??preferences?.user_name??"";
  const enabled=(config?.cellar_enabled??preferences?.enabled??Boolean(entity&&(userId||userName)))===true;
  return {enabled,entity,userId,userName,
    minOpen:cellarSeconds(config?.cellar_min_open_seconds??preferences?.min_open_seconds,3,300),
    timeout:cellarSeconds(config?.cellar_timeout_seconds??preferences?.timeout_seconds,60,3600)};
}
function effectiveDoorTriggers(config={},preferences={}){
  if(Array.isArray(config?.door_triggers)){
    return config.door_triggers.filter(r=>r&&typeof r==="object").map(r=>({
      enabled:r.enabled===true,entity:typeof r.entity_id==="string"?r.entity_id:"",
      userId:typeof r.user_id==="string"?r.user_id:"",userName:typeof r.user_name==="string"?r.user_name:"",
      location:typeof r.location==="string"?r.location:"",
      minOpen:cellarSeconds(r.min_open_seconds,3,300),timeout:cellarSeconds(r.timeout_seconds,60,3600)
    }));
  }
  const old=effectiveCellarSettings(config,preferences);
  return old.enabled||old.entity||old.userId||old.userName?[{...old,location:"Kelder"}]:[];
}
function doorTriggerConfig(row){
  return {enabled:row.enabled,entity_id:row.entity,user_id:row.userId,user_name:row.userName,location:row.location,min_open_seconds:row.minOpen,timeout_seconds:row.timeout};
}
function doorTriggerKey(row){
  return JSON.stringify([row.entity,row.userId,row.userName,row.location,row.minOpen,row.timeout]);
}
function doorCloseObserved(previous,current,minOpen,now){
  return Boolean(previous&&previous.state==="on"&&current.state==="off"&&
    Number.isFinite(previous.changed)&&Number.isFinite(current.changed)&&current.changed-previous.changed>=minOpen*1000&&
    now-current.changed<=10000&&current.changed<=now+1000);
}
// One current view and one in-flight request per HA connection, shared by
// the cards and their editors. Never add dashboard data to hass.states.
const dashboardViews = new WeakMap();
const dashboardWarning = "Eetplanning kon de gegevens niet verversen. Nieuwe poging over 10 seconden.";

async function readDashboard(hass, sensor, entry) {
  try {
    const result = await hass.callWS({
      type:"call_service", domain:"eetplanning", service:"get_view",
      service_data:{}, return_response:true
    });
    const view = result?.response ?? result;
    if (!view?.today || view.revision !== entry.revision) {
      // A newer change may have reached the server before its state event.
      throw Error("Onverwachte revisie");
    }
    entry.state = {...sensor, attributes:view};
  } catch {
    // Preserve the last complete view, including the previous revision.
    entry.state = {...sensor, dashboardWarning, attributes:entry.state.attributes};
    entry.retryAt = Date.now() + 10000;
  }
}

function dashboardState(card) {
  const hass = card._hass;
  const config = card.config ?? card._config;
  const entity = config?.entity || "sensor.eetplanning_vandaag";
  const sensor = hass?.states[entity];
  const revision = sensor?.attributes?.revision;
  if (!config || !revision || sensor.state === "unavailable") {
    card._viewEntry = null;
    return config ? sensor : undefined; // Older servers still supply a full view.
  }

  const connection = hass.connection || hass.callWS;
  let entry = dashboardViews.get(connection);
  if (entry?.revision !== revision || entry.retryAt <= Date.now()) {
    entry = {revision, state:entry?.state ?? {dashboardPending:true}};
    dashboardViews.set(connection, entry);
    entry.ready = readDashboard(hass, sensor, entry);
  }
  if (card._viewEntry !== entry) {
    card._viewEntry = entry;
    entry.ready.then(() => {
      if (card._viewEntry !== entry || dashboardViews.get(connection) !== entry) return;
      card.hass = card._hass;
      if (entry.retryAt) {
        setTimeout(() => {
          if (card.isConnected && card._viewEntry === entry) card.hass = card._hass;
        }, Math.max(0, entry.retryAt - Date.now()));
      }
    });
  }
  return entry.state;
}

class EetplanningCardEditor extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});}
  setConfig(config){this._config={...config};this._state=dashboardState(this);this.render();}
  set hass(hass){
    const previous=this._state,first=!this._hass;
    this._hass=hass;
    this._state=dashboardState(this);
    if(previous!==this._state||first){
      const relevant=a=>JSON.stringify([a?.storage_locations,a?.cellar_popup]);
      if(first||relevant(previous?.attributes)!==relevant(this._state?.attributes))this.render();
    }
  }
  emit(changes){
    this._config={...this._config,...changes};
    this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:{...this._config}},bubbles:true,composed:true}));
    this.render();
  }
  render(){
    if(!this._config)return;
    const root=this.shadowRoot,c=this._config,h=this._hass,recipeOnly=c.type==="custom:eetplanning-recipes-card";
    const prefs=this._state?.attributes?.cellar_popup;
    const triggers=effectiveDoorTriggers(c,prefs);
    const node=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
    const css=node("style");css.textContent=`
      :host{display:block;color:var(--primary-text-color);font:inherit}
      .form{display:flex;flex-direction:column;gap:12px;padding:8px 0}
      label{display:flex;flex-direction:column;gap:4px;font-size:13px;font-weight:500;min-width:0}
      input,select,button{box-sizing:border-box;font:inherit;color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:8px;padding:10px;background:var(--secondary-background-color);min-height:40px;width:100%}
      input[type=checkbox]{width:20px;min-height:20px;flex-shrink:0;margin:0}
      .toggle{display:flex;flex-direction:row;align-items:center;gap:10px}
      .heading{font-size:16px;font-weight:600;margin-top:8px}.hint{font-size:12px;color:var(--secondary-text-color);line-height:1.45}
      .warn{color:var(--warning-color,#e4a126)}.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
      button{cursor:pointer;font-weight:600;background:color-mix(in srgb,var(--primary-color) 12%,var(--card-background-color))}
      button:disabled{opacity:.5;cursor:default}.trigger-card{display:flex;flex-direction:column;gap:10px;border:1px solid var(--divider-color);border-radius:12px;padding:12px}.trigger-head{display:flex;align-items:center;justify-content:space-between;gap:8px}.trigger-head button{width:auto;min-width:40px;padding:6px 10px}.trigger-card>.toggle{margin:0}
    `;
    const form=node("div");form.className="form";
    const hint=(text,warning=false)=>{const n=node("div",text);n.className="hint"+(warning?" warn":"");return n;};
    const field=(label,value,commit,options={})=>{
      const wrap=node("label",label),input=node("input");input.type=options.type||"text";input.value=value??"";
      if(options.placeholder)input.placeholder=options.placeholder;
      if(options.list)input.setAttribute("list",options.list);
      if(options.type==="number"){input.min="0";input.max=String(options.max);input.step="1";}
      input.onchange=()=>{if(options.type==="number"){const number=Number(input.value);if(input.value===""||!Number.isInteger(number)||number<0||number>options.max){input.value=value;return;}commit(number);}else commit(input.value.trim());};
      wrap.append(input);return wrap;
    };
    form.append(field("Eetplanning-entiteit",c.entity||"sensor.eetplanning_vandaag",v=>this.emit({entity:v||"sensor.eetplanning_vandaag"})));
    if(!recipeOnly){
      form.append(field("Boodschappenlijst (leeg voor centrale lijst)",c.shopping_entity||"",v=>this.emit({shopping_entity:v.trim()})));
      const head=node("div","Automatische voorraadtriggers");head.className="heading";form.append(head);
      form.append(hint("Open een voorraadlocatie automatisch bij het sluiten van een deur. Gebruik een apart HA-account voor het Wall Display."));
      const list=node("datalist");list.id="eetplanning-door-entities";
      for(const [id,s] of Object.entries(h?.states||{}).filter(([id])=>id.startsWith("binary_sensor.")).sort(([a],[b])=>a.localeCompare(b))){const opt=node("option");opt.value=id;opt.label=s.attributes?.friendly_name||id;list.append(opt);}
      form.append(list);
      const save=rows=>this.emit({door_triggers:rows.map(doorTriggerConfig)});
      if(!triggers.length)form.append(hint("Nog geen automatische triggers ingesteld."));
      triggers.forEach((state,index)=>{
        const update=changes=>save(triggers.map((row,i)=>i===index?{...row,...changes}:row));
        const box=node("div");box.className="trigger-card";
        const title=node("div");title.className="trigger-head";title.append(node("strong",(state.location||"Voorraadlocatie")+" · trigger "+(index+1)));
        const remove=node("button","×");remove.type="button";remove.setAttribute("aria-label","Verwijder trigger "+(index+1));remove.onclick=()=>save(triggers.filter((_,i)=>i!==index));title.append(remove);box.append(title);
        const toggle=node("label");toggle.className="toggle";const check=node("input");check.type="checkbox";check.checked=state.enabled;
        check.onchange=()=>update({enabled:check.checked});toggle.append(check,node("span","Ingeschakeld"));box.append(toggle);
        const locationLabel=node("label","Voorraadlocatie"),location=node("select");
        const known=storageLocations(this._state?.attributes);for(const name of ["",...known,...(state.location&&!known.includes(state.location)?[state.location]:[])]){const opt=node("option",name||"Kies locatie…");opt.value=name;location.append(opt);}
        location.value=state.location;location.onchange=()=>update({location:location.value});locationLabel.append(location);box.append(locationLabel);
        box.append(field("Deursensor (entiteit)",state.entity,v=>update({entity:v}),{list:list.id,placeholder:"binary_sensor.deur"}));
        box.append(field("HA-gebruikersnaam (exact)",state.userName,v=>update({userName:v,userId:""}),{placeholder:"Gebruikersnaam Wall Display"}));
        const use=node("button",h?.user?.name?"Gebruik huidig account: "+h.user.name:"Gebruik huidig account");use.type="button";use.disabled=!h?.user?.id;
        use.onclick=()=>update({userId:h.user.id,userName:h.user.name||""});box.append(use);
        if(state.userId)box.append(hint("Vastgelegd op gebruikers-ID"+(state.userName?" ("+state.userName+")":"")+"."));
        const pair=node("div");pair.className="pair";
        pair.append(field("Minimaal open (sec.)",state.minOpen,v=>update({minOpen:v}),{type:"number",max:300}),
          field("Automatisch sluiten (sec.)",state.timeout,v=>update({timeout:v}),{type:"number",max:3600}));
        box.append(pair);
        if(state.enabled&&(!state.entity||!state.location||!(state.userId||state.userName)))box.append(hint("Nog niet actief: kies een locatie, deursensor en gebruikersaccount.",true));
        else if(state.enabled&&(!state.entity.startsWith("binary_sensor.")||(h&&!h.states[state.entity])))box.append(hint("De gekozen binaire deursensor is niet gevonden.",true));
        form.append(box);
      });
      const add=node("button","+ Trigger toevoegen");add.type="button";add.onclick=()=>save([...triggers,{enabled:false,entity:"",userId:"",userName:"",location:"",minOpen:3,timeout:60}]);form.append(add);
      form.append(hint("0 seconden sluiten = popup blijft open. Elke trigger reageert alleen op het gekozen account zolang de kaart zichtbaar en geladen is. Een al geopende popup wordt niet vervangen."));
    }
    root.replaceChildren(css,form);
  }
}
class EetplanningCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.resetForm();
    this.tab="today";
    this.busy=false;
    this.error="";
    this.shoppingItems=null;
    this.shoppingLoading=false;
    this.shoppingError="";
    this.shoppingRequest=0;
    this.popup=null;
    this.popupMode="all";
    this.popupName="";
    this.freezerSession=new Map();
    this.undoStacks={stock:[],freezer:[]};
    this.newItem="";
    this.stockQuery="";
    this.stockCategory="Alle";
    this.stockLocation="Alle";
    this.cellarObservation=new Map();this.autoCellar=false;this.cellarTimer=null;this.autoDoorTimeout=60;
  }
  disconnectedCallback(){this.stopCellarTimer();this.cellarObservation.clear();}
  resetForm() { this.rating=null; this.portions=0; this.freezerNote=""; this.edit=false; this.details=false; this.mealUsage=null; this.mealPick=""; this.mealAlternatives=null; }
  static getStubConfig() { return {entity:"sensor.eetplanning_vandaag"}; }
  get shoppingEntity(){return this.config?.shopping_entity||this._hass?.states[this.config?.entity||"sensor.eetplanning_vandaag"]?.attributes?.shopping_entity||"todo.eetplanning_boodschappen";}
  scheduleRegistration(time){
    // Re-render once when the registration time is reached; never interrupt an open popup or edit.
    clearTimeout(this._registrationTimer);
    const start=registrationStart(time);if(start===null)return;
    const now=new Date(),wait=(start*60-(now.getHours()*3600+now.getMinutes()*60+now.getSeconds()))*1000;
    if(wait<=0)return;
    this._registrationTimer=setTimeout(()=>{this._registrationTimer=null;if(!this.isConnected)return;if(this.popup||this.edit||this.busy){this.scheduleRegistration(time);setTimeout(()=>{if(this.isConnected&&!this.popup&&!this.edit&&!this.busy)this.render();},60000);return;}this.render();},wait+500);
  }
  static getConfigElement(){return document.createElement("eetplanning-card-editor");}
  setConfig(config) {
    this.config={...EetplanningCard.getStubConfig(),...config};
    this.cellarObservation.clear();this.stopCellarTimer();this.autoCellar=false;
    this._state=dashboardState(this);
    this._shoppingState=this._hass?.states[this.shoppingEntity];
    this.shoppingRequest++; this.shoppingItems=null; this.shoppingLoading=false; this.shoppingError="";
    this.resetForm(); this.render();
    if(this.tab==="shopping" && this._hass) this.loadShopping();
  }
  set hass(value) {
    const oldList=this.shoppingEntity;
    this._hass=value;
    if(oldList!==this.shoppingEntity){
      this.shoppingRequest++;this.shoppingLoading=false;this.shoppingItems=null;this.shoppingError="";
    }
    const state=dashboardState(this);
    const shoppingState=value.states[this.shoppingEntity];
    const shoppingChanged=shoppingState!==this._shoppingState;
    const autoChanged=JSON.stringify(state?.attributes?.automatic_shopping||{})!==JSON.stringify(this._state?.attributes?.automatic_shopping||{});
    this._shoppingState=shoppingState;
    if(this.libraryCard){if(state!==this._state){this._state=state;this.render();}return;}
    if((shoppingChanged||autoChanged||this.shoppingItems===null)&&!this.shoppingLoading&&!this.busy&&shoppingState) this.loadShopping();
    if(state===this._state) { this.observeCellar(value);if(shoppingChanged && (this.tab==="shopping"||this.popup)) this.render(); return; }
    this._state=state;
    const t=state?.attributes?.today;
    const key=t ? t.date+":"+t.recipe_id+":"+t.name+":"+t.servings+":"+t.planned_freezer_portions : "";
    if(key!==this.key || t?.done) {
      this.key=key; this.resetForm(); this.error="";
    }
    this.render();this.observeCellar(value);
  }
  getCardSize() { return 3; }
  getGridOptions() { return {columns:12,rows:"auto",min_columns:6}; }
  node(tag,text,cls) {
    const n=document.createElement(tag);
    if(text!==undefined) n.textContent=text;
    if(cls) n.className=cls;
    return n;
  }
  icon(name) {
    const n=this.node("ha-icon"); n.setAttribute("icon","mdi:"+name);
    return n;
  }
  button(text,fn,disabled=false,cls="") {
    const b=this.node("button",text,cls);
    b.type="button"; b.disabled=disabled||this.busy;
    b.onclick=fn; return b;
  }
  ratingSummary(rating) {
    if(!Number.isInteger(rating)||rating<1||rating>5) return null;
    const row=this.node("div",undefined,"rating-summary");
    row.append(this.node("span","★".repeat(rating)+"☆".repeat(5-rating),"rating-stars"),
      this.node("span",EETPLANNING_RATING_LABELS[rating],"small"));
    return row;
  }
  fmt(value,short=false) {
    if(!value) return "";
    const d=new Date(value+"T12:00:00");
    return isNaN(d.getTime()) ? value : new Intl.DateTimeFormat("nl-NL",short ?
      {weekday:"short",day:"numeric",month:"short"} :
      {weekday:"long",day:"numeric",month:"long"}).format(d);
  }
  link(value) {
    if(!value) return null;
    try {
      const url=new URL(value);
      if(!["https:","http:"].includes(url.protocol)||url.username||url.password) return null;
      const a=this.node("a",undefined,"link");
      a.href=url.href; a.target="_blank"; a.rel="noopener noreferrer";
      a.append(this.icon("open-in-new"),this.node("span","Bekijk recept"));
      return a;
    } catch { return null; }
  }
  showSwap(source,today) {
    if(this.busy||source.done||today.done||source.started||today.started||source.date<=today.date||!source.name)return;
    this.swapSelection={first_date:today.date,second_date:source.date,expected_first:today.plan_identity,expected_second:source.plan_identity,todayName:today.name,sourceName:source.name};
    this.error="";this.render();
  }
  bindLongPress(node,action) {
    let timer=null,start=null;
    const cancel=()=>{if(timer!==null)clearTimeout(timer);timer=null;start=null;};
    node.addEventListener("pointerdown",e=>{
      if(!e.isPrimary||e.button!==0||e.target.closest("button,a,input,select"))return;
      cancel();start={x:e.clientX,y:e.clientY,id:e.pointerId};
      timer=setTimeout(()=>{timer=null;start=null;if(node.isConnected&&!this.busy)action();},600);
    });
    node.addEventListener("pointermove",e=>{if(start&&(e.pointerId!==start.id||Math.hypot(e.clientX-start.x,e.clientY-start.y)>10))cancel();});
    for(const event of ["pointerup","pointercancel","pointerleave","lostpointercapture"])node.addEventListener(event,cancel);
    node.addEventListener("contextmenu",e=>{if(!e.target.closest("a,button"))e.preventDefault();});
  }
  async confirmSwap() {
    const s=this.swapSelection;if(!s||this.busy)return;
    const payload={first_date:s.first_date,second_date:s.second_date,expected_first:s.expected_first,expected_second:s.expected_second};
    if(await this.call("swap_plan",payload)){this.swapSelection=null;this.resetForm();this.tab="today";this.render();}
  }
  mealMissing(t) {
    if(!t||t.done||!t.recipe_id)return [];
    const key=v=>String(v).trim().toLocaleLowerCase("nl");
    const result=new Map();
    for(const x of t.stock_shortages||[]){
      result.set(key(x.name),{name:x.name,detail:"Nog nodig: "+stockFmt(x.required-x.quantity)+" "+x.unit+" · voorraad "+stockFmt(x.quantity)+" / "+stockFmt(x.required)});
    }
    const names=new Set((t.shopping_items||[]).map(key));
    if(!this.shoppingError&&Array.isArray(this.shoppingItems)){
      for(const x of this.shoppingItems){
        if(x.status==="completed"||!x.summary||!names.has(key(x.summary)))continue;
        if(!result.has(key(x.summary)))result.set(key(x.summary),{name:x.summary,detail:"Nog op boodschappenlijst"});
      }
    }
    return [...result.values()];
  }
  mealBasket(t,today) {
    const missing=this.mealMissing(t);
    if(!missing.length)return null;
    const b=this.button("",()=>{this.mealAlertDate=this.mealAlertDate===t.date?null:t.date;this.render();},false,"meal-basket "+(t.date===today?"urgent":"upcoming"));
    b.append(this.icon("basket-outline"),this.node("span",String(missing.length),"meal-basket-count"));
    b.title=missing.map(x=>x.name).join(", ");
    b.setAttribute("aria-label",missing.length+" ontbrekende boodschappen: "+b.title);
    b.setAttribute("aria-expanded",String(this.mealAlertDate===t.date));
    return b;
  }
  mealAlert(t,today) {
    const missing=this.mealMissing(t);
    if(!missing.length||this.mealAlertDate!==t.date)return null;
    const box=this.node("div",undefined,"meal-alert "+(t.date===today?"urgent":"upcoming"));
    box.append(this.node("strong","Nog nodig voor deze maaltijd"));
    for(const item of missing){
      const row=this.node("div",undefined,"meal-alert-line");
      row.append(this.node("span",item.name),this.node("span",item.detail,"small"));box.append(row);
    }
    box.append(this.button("Boodschappen bekijken",()=>this.openTab("shopping"),false,"back full"));
    return box;
  }
  mealAlternativeNames(name,stock,recorded){
    const original=stock[name];
    if(!original)return [];
    const key=x=>String(x||"").trim().toLocaleLowerCase("nl");
    // Suggest same comparison group first, then other articles from the same
    // category. Broad categories are suggestions only, never automatic swaps.
    const group=key(original.comparison_group),category=key(original.category);
    return Object.keys(stock).filter(n=>n!==name&&!recorded.has(n)&&!this.mealUsage.has(n)&&stock[n].quantity>0)
      .map(n=>({name:n,rank:group&&key(stock[n].comparison_group)===group?0:category&&key(stock[n].category)===category?1:2}))
      .filter(x=>x.rank<2).sort((a,b)=>a.rank-b.rank||a.name.localeCompare(b.name,"nl")).map(x=>x.name);
  }
  addMealAlternative(original,name,mode,stock,recorded){
    if(this.busy||recorded.has(name)||this.mealUsage.has(name)||!stock[name]||!this.mealUsage.has(original))return;
    const from=this.mealUsage.get(original),source=stock[original],target=stock[name];
    let amount=Number(target.step)||1;
    // Transfer the selected amount only between articles with matching units.
    // Otherwise use the alternative's configured step and let the user adjust it.
    if(mode==="replace"&&source?.unit===target.unit&&Number(from.amount)>0)amount=Number(from.amount);
    const available=target.quantity;
    if(available==null||available<=0)return;
    amount=Math.round(Math.min(amount,available)*1000)/1000;
    if(amount<=0)return;
    if(mode==="replace")this.mealUsage.delete(original);
    this.mealUsage.set(name,{amount:String(amount),include:true});
    this.mealAlternatives=null;this.render();
  }
  mealPortionText(record,raw){
    const size=Number(record?.portion_size),amount=Number(raw);
    if(!(size>0)||String(raw).trim()===""||!Number.isFinite(amount)||amount<0)return "";
    const portions=amount/size;
    const approx=Math.abs(portions-Math.round(portions*1000)/1000)>1e-9?"≈ ":"";
    return approx+stockFmt(portions)+" "+(portions===1?"portie":"porties")+" · "+stockFmt(size)+" "+record.unit+" per portie";
  }
  renderMealUsage(card,t,a) {
    const stock=a.stock||{}, recorded=new Map((t.stock_items||[]).filter(x=>x.recorded).map(x=>[x.name,x]));
    if(this.mealUsage===null){
      this.mealUsage=new Map((t.stock_items||[]).filter(x=>!x.recorded&&Object.hasOwn(stock,x.name)).map(x=>[x.name,{amount:String(x.suggested_amount??x.step??1),include:x.quantity!=null&&x.quantity>=(x.suggested_amount??x.step??1)}]));
    }
    const section=this.node("div",undefined,"meal-stock-section");
    section.append(this.node("div","Voorraadverbruik","title"),this.node("div","Pas aan wat je daadwerkelijk hebt gebruikt. Haal weg wat je niet hebt gebruikt; voeg andere artikelen toe.","small"));
    for(const [name,r] of recorded){
      const row=this.node("div",undefined,"meal-stock-line");
      row.append(this.node("div",name,"spacer"),this.node("span","✓ Al afgeboekt"+(r.usage?.amount!=null?" ("+stockFmt(r.usage.amount)+" "+(r.usage.unit||r.unit)+")":""),"small"));
      section.append(row);
    }
    for(const [name,entry] of this.mealUsage){
      if(recorded.has(name))continue;
      const r=stock[name];
      const line=this.node("div",undefined,"meal-stock-entry");line.dataset.key=name;
      const top=this.node("div",undefined,"row meal-stock-top");
      const label=this.node("div",undefined,"spacer");
      label.append(this.node("strong",name),this.node("div",r?("Voorraad: "+(r.quantity==null?"onbekend":stockFmt(r.quantity)+" "+r.unit)):"Artikel niet beschikbaar","small"));
      const input=this.node("input");input.type="number";input.min="0.001";input.step="0.001";input.inputMode="decimal";input.value=entry.amount;input.disabled=this.busy;
      input.setAttribute("aria-label","Verbruik "+name);
      input.oninput=ev=>{
        entry.amount=ev.currentTarget.value;
        const wrap=ev.currentTarget.closest(".meal-stock-entry");
        const amount=Number(entry.amount);
        const info=wrap?.querySelector(".meal-portion-equivalent");
        if(info)info.textContent=this.mealPortionText(r,entry.amount);
        const minus=wrap?.querySelector(".meal-amount-minus"),plus=wrap?.querySelector(".meal-amount-plus");
        if(minus)minus.disabled=this.busy||!(amount>0);
        if(plus)plus.disabled=this.busy||r?.quantity==null||amount>=r.quantity;
      };
      const check=this.node("input");check.type="checkbox";check.checked=entry.include;check.disabled=this.busy;check.setAttribute("aria-label","Afboeken "+name);check.onchange=ev=>{entry.include=ev.currentTarget.checked;};
      const remove=this.button("×",()=>{this.mealUsage.delete(name);this.render();},false,"step");remove.setAttribute("aria-label","Verwijder "+name);
      top.append(check,label,remove);line.append(top);
      const controls=this.node("div",undefined,"row meal-amount-controls");
      const stockStep=Number(r?.step)||1,portionSize=Number(r?.portion_size)||0,limit=r?.quantity;
      const portionMode=portionSize>0&&entry.portionMode!==false;
      const step=portionMode?portionSize:stockStep;
      const adjust=delta=>{
        if(this.busy)return;
        const current=Number(entry.amount)||0;
        const next=Math.max(0,Math.min(limit==null?1000000:limit,Math.round((current+delta)*1000)/1000));
        entry.amount=String(next);entry.include=next>0&&limit!=null&&next<=limit;this.render();
      };
      const minus=this.button("−",()=>adjust(-step),this.busy||!(Number(entry.amount)>0),"step meal-amount-minus");
      minus.setAttribute("aria-label","Verminder "+name+" met "+stockFmt(step));
      const plus=this.button("+",()=>adjust(step),this.busy||limit==null||Number(entry.amount)>=limit,"step meal-amount-plus");
      plus.setAttribute("aria-label","Verhoog "+name+" met "+stockFmt(step));
      controls.append(minus,input,plus,this.node("span",r?.unit||"","small"));
      const alternatives=this.mealAlternativeNames(name,stock,recorded);
      const alt=this.button("Alternatieven",()=>{this.mealAlternatives=this.mealAlternatives===name?null:name;this.render();},this.busy,"back meal-alt-toggle");
      alt.setAttribute("aria-expanded",String(this.mealAlternatives===name));controls.append(alt);line.append(controls);
      if(portionSize>0){
        const portionRow=this.node("div",undefined,"meal-portion-row");
        portionRow.append(this.node("span",this.mealPortionText(r,entry.amount),"small meal-portion-equivalent"));
        if(portionSize!==stockStep){
          const toggle=this.button(portionMode?"± 1 portie":"± "+stockFmt(stockStep)+" "+r.unit,()=>{entry.portionMode=!portionMode;this.render();},this.busy,"back meal-portion-mode");
          toggle.setAttribute("aria-label","Wissel stapgrootte voor "+name);toggle.setAttribute("aria-pressed",String(portionMode));portionRow.append(toggle);
        }
        line.append(portionRow);
      }
      if(this.mealAlternatives===name){
        const choices=this.node("div",undefined,"meal-alt-choices");
        if(alternatives.length)choices.append(this.node("div","Suggesties uit dezelfde productgroep of categorie","small"));
        else choices.append(this.node("div","Geen vergelijkbare artikelen op voorraad. Kies hieronder een ander artikel.","small"));
        const all=Object.keys(stock).filter(n=>n!==name&&!this.mealUsage.has(n)&&!recorded.has(n)&&stock[n].quantity>0).sort((a,b)=>a.localeCompare(b,"nl"));
        const select=this.node("select",undefined,"spacer");select.setAttribute("aria-label","Alternatief voor "+name);
        const first=this.node("option","Kies alternatief…");first.value="";select.append(first);
        for(const n of [...alternatives,...all.filter(n=>!alternatives.includes(n))]){
          const option=this.node("option",(alternatives.includes(n)?"★ ":"")+n+" · "+stockFmt(stock[n].quantity)+" "+stock[n].unit);option.value=n;select.append(option);
        }
        const actions=this.node("div",undefined,"row");
        const replace=this.button("Vervangen",()=>this.addMealAlternative(name,select.value,"replace",stock,recorded),true,"back");
        const combine=this.button("Ook gebruiken",()=>this.addMealAlternative(name,select.value,"combine",stock,recorded),true,"back");
        select.onchange=ev=>{const value=ev.currentTarget.value;const wrap=ev.currentTarget.closest(".meal-alt-choices");for(const b of wrap?.querySelectorAll("button")||[])b.disabled=!value||this.busy;};
        // Resolve the live select when the popup DOM has been updated in place.
        replace.onclick=ev=>this.addMealAlternative(name,ev.currentTarget.closest(".meal-alt-choices")?.querySelector("select")?.value,"replace",stock,recorded);
        combine.onclick=ev=>this.addMealAlternative(name,ev.currentTarget.closest(".meal-alt-choices")?.querySelector("select")?.value,"combine",stock,recorded);
        actions.append(replace,combine);choices.append(select,actions);line.append(choices);
      }
      section.append(line);
    }
    const add=this.node("div",undefined,"row");
    const select=this.node("select",undefined,"spacer");select.setAttribute("aria-label","Ander voorraadartikel");select.disabled=this.busy;
    const names=Object.keys(stock).filter(n=>!this.mealUsage.has(n)&&!recorded.has(n)).sort((a,b)=>a.localeCompare(b,"nl"));
    for(const name of ["",...names]){const opt=this.node("option",name||"Ander voorraadartikel…");opt.value=name;select.append(opt);}
    select.value=names.includes(this.mealPick)?this.mealPick:"";
    select.onchange=ev=>{this.mealPick=ev.currentTarget.value;button.disabled=!this.mealPick||this.busy;};
    const button=this.button("+",()=>{const name=this.mealPick,r=stock[name];if(!r||this.mealUsage.has(name)||recorded.has(name))return;this.mealUsage.set(name,{amount:String(r.step??1),include:r.quantity!=null&&r.quantity>=(r.step??1)});this.mealPick="";this.render();},!select.value,"step");
    add.append(select,button);section.append(add);card.append(section);
  }
  openMealRegistration(t){
    if(this.busy||!t.recipe_id||t.done)return;
    this.resetForm();this.portions=t.planned_freezer_portions||0;
    this.mealRegistration={date:t.date,recipe_id:t.recipe_id};
    this.edit=true;this.openPopup("registration");
  }
  registrationValid(t){
    return Boolean(this.mealRegistration&&t?.recipe_id===this.mealRegistration.recipe_id&&t.date===this.mealRegistration.date&&!t.done&&this.edit);
  }
  renderMealRegistration(body,a){
    const t=a.today;
    const results=this.node("div",undefined,"popup-results meal-registration");
    if(!this.registrationValid(t)){
      results.append(this.node("div",t?.done?"Maaltijd geregistreerd.":"De maaltijd is gewijzigd. Sluit en open de registratie opnieuw.","small"));
      body.append(results);return;
    }
    results.append(this.node("div",t.name,"title"));
    if(t.from_freezer){results.append(this.node("div",t.servings+" porties uit vriezer · "+(t.freezer_taken?"al afgeboekt":"worden bij opslaan afgeboekt"),"small"));for(const b of t.freezer_allocations||[]){if(b.note)results.append(this.node("div",b.note,"small"));}}
    else if(!(t.stock_items||[]).length)results.append(this.node("div","Geen gekoppelde voorraadartikelen. Voeg hieronder zelf gebruikte artikelen toe.","small warn"));
        this.renderMealUsage(results,t,a);
        if(t.rating==null) {
          const line=this.node("div",undefined,"rating-compact-row"),label=this.node("div",undefined,"rating-compact-label");
          label.append(this.node("span","Beoordeling"),this.node("span",this.rating?EETPLANNING_RATING_LABELS[this.rating]:"Optioneel","small"));
          const options=this.node("div",undefined,"rating-compact-stars");
          options.setAttribute("role","group");options.setAttribute("aria-label","Beoordeling");
          for(let i=1;i<=5;i++){
            const selected=i===this.rating,filled=i<=(this.rating||0);
            const b=this.button(filled?"★":"☆",()=>{this.rating=selected?null:i;this.render();},false,"rating-star"+(filled?" filled":"")+(selected?" selected":""));
            b.setAttribute("aria-label",i+" sterren: "+EETPLANNING_RATING_LABELS[i]);b.setAttribute("aria-pressed",String(selected));b.title=EETPLANNING_RATING_LABELS[i];options.append(b);
          }
          line.append(label,options);results.append(line);
        }
        const row=this.node("div",undefined,"row");
        row.append(this.node("span","Invriezen"),this.node("span",undefined,"spacer"),
          this.button("−",()=>{this.portions--;this.render();},this.portions===0,"step"),
          this.node("strong",String(this.portions),"count"),
          this.button("+",()=>{this.portions++;this.render();},this.portions>=100,"step"));
        if(!t.from_freezer)results.append(row);
        if(!t.from_freezer&&this.portions>0){const label=this.node("label",undefined,"stock-edit-field");label.append(this.node("span","Notitie ingevroren porties (optioneel)","small"));const input=this.node("textarea");input.rows=2;input.maxLength=500;input.placeholder="Bijv. zonder rookworst";input.value=this.freezerNote;input.setAttribute("aria-label","Notitie ingevroren porties");input.oninput=ev=>{this.freezerNote=ev.currentTarget.value;};label.append(input);results.append(label);}


    body.append(results);
  }
  async saveMeal(t) {
    const live=this._state?.attributes||{},current=live.today||{};
    if(current.date!==t.date||current.recipe_id!==t.recipe_id||current.done){this.error="Maaltijd gewijzigd; open opnieuw";this.render();return;}
    const used=new Set((current.stock_items||[]).filter(x=>x.recorded).map(x=>x.name)),stock=live.stock||{},usage=[];
    for(const [name,row] of this.mealUsage||[]){
      if(!row.include||used.has(name))continue;
      const amount=Number(row.amount),r=stock[name];
      if(!r||r.quantity==null||!Number.isFinite(amount)||amount<=0||amount>r.quantity||Math.abs(amount*1000-Math.round(amount*1000))>0.00001){this.error="Controleer voorraadverbruik: "+name;this.render();return;}
      usage.push({name,amount,expected:{quantity:r.quantity,unit:r.unit}});
    }
    const ok=await this.call("finish_meal",{date:t.date,recipe_id:t.recipe_id,rating:t.rating==null?this.rating:null,portions:this.portions,freezer_note:this.portions?this.freezerNote.trim()||null:null,stock_usage:usage});
    if(ok&&this.popup==="registration")this.closePopup();
  }
  async call(service,payload) {
    if(this.busy) return;
    const kind=this.popup;
    const track=Boolean(this.undoStacks[kind])&&["adjust_stock","record_stock_use","consume_freezer"].includes(service);
    const token=track?Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,"0")).join(""):null;
    const label=payload.name||this.freezerSession.get(payload.batch_id)?.name||"Voorraad";
    this.busy=true; this.error=""; this.render();
    try {
      await this._hass.callService("eetplanning",service,{payload:track?{...payload,undo_id:token}:payload});
      if(track) {
        this.undoStacks[kind].push({token,label});
        if(this.undoStacks[kind].length>50) this.undoStacks[kind].shift();
      }
      if(service==="finish_meal") this.resetForm();
      if(!this.libraryCard&&["set_stock","adjust_stock","record_stock_use","finish_meal","set_prep_task","undo_inventory","set_preferences","upsert_product","add_product_to_stock","delete_product","delete_stock"].includes(service)&&this._hass.states[this.shoppingEntity])await this.loadShopping();
      return true;
    } catch(e) { this.error=e.message||String(e); return false; }
    finally { this.busy=false; this.render(); }
  }
  async undoLast() {
    const stack=this.undoStacks[this.popup];
    const action=stack?.[stack.length-1];
    if(!action||this.busy)return;
    const ok=await this.call("undo_inventory",{undo_id:action.token});
    if(ok){stack.pop();this.render();}
  }
  openTab(tab) {
    this.stopCellarTimer();this.autoCellar=false;
    this.swapSelection=null;this.mealAlertDate=null;
    this.tab=tab; this.popup=null; this.stockEditor=null; this.error=""; this.render();
    if(tab==="shopping") this.loadShopping();
  }
  async loadShopping() {
    if(!this._hass || !this.config) return;
    const request=++this.shoppingRequest;
    const entity=this.shoppingEntity;
    if(!this._hass.states[entity]) {
      this.shoppingItems=null; this.shoppingLoading=false;
      this.shoppingError="Boodschappenlijst niet beschikbaar"; this.render(); return;
    }
    this.shoppingLoading=true; this.shoppingError=""; this.render();
    try {
      const result=await this._hass.callWS({
        type:"call_service",domain:"todo",service:"get_items",
        target:{entity_id:entity},
        service_data:{status:["needs_action","completed"]},
        return_response:true
      });
      if(request!==this.shoppingRequest) return;
      const items=(result.response||result)[entity]?.items;
      if(!Array.isArray(items)) throw new Error("Onverwacht antwoord van boodschappenlijst");
      this.shoppingItems=items;
    } catch(e) {
      if(request===this.shoppingRequest) this.shoppingError=e.message||String(e);
    } finally {
      if(request===this.shoppingRequest) { this.shoppingLoading=false; this.render(); }
    }
  }
  async shoppingAction(service,data) {
    if(this.busy||this.shoppingLoading) return;
    this.busy=true; this.shoppingError=""; this.render();
    try {
      await this._hass.callService("todo",service,data,{entity_id:this.shoppingEntity});
      if(service==="add_item") this.newItem="";
      await this.loadShopping();
    } catch(e) { this.shoppingError=e.message||String(e); }
    finally { this.busy=false; this.render(); }
  }
  onList(name) {
    return (this.shoppingItems||[]).some(x=>x.status!=="completed" && x.summary?.trim().toLowerCase()===name.trim().toLowerCase());
  }
  addShopping(name) {
    name=name.trim();
    if(name && !this.onList(name)) this.shoppingAction("add_item",{item:name,description:"Vaste boodschappen"});
  }
  editStock(name,record) {
    this.deleteConfirm=null;
    const unit=record.unit||"verpakking";
    const physical=PHYSICAL_UNITS[unit];
    const kind=physical?(physical[0]==="kg"?"weight":"volume"):["kg","liter"].includes(record.comparison_unit)?"content":"count";
    this.stockEditor={name,new_name:name,quantity:record.quantity??"",unit,originalUnit:unit,minimum:record.minimum??1,category:record.category||"Overig",
      step:record.step??1,package_size:record.package_size??1,package_unit:record.package_unit||"verpakking",package_price:record.package_price??"",
      comparison_size:record.comparison_size??physical?.[1]??1,comparison_unit:record.comparison_unit||physical?.[0]||"stuk",comparison_group:record.comparison_group||name,portion_size:record.portion_size??"",display_mode:record.display_mode||"stock",kind,target_quantity:record.target_quantity??"",minimum_locked:record.minimum_locked===true,storage_location:record.storage_location||""};
    this.error="";this.render();
  }
  stockPricePreview(e) {
    const price=Number(e.package_price),size=Number(e.package_size)*Number(e.comparison_size);
    if(String(e.package_price).trim()===""||!Number.isFinite(price)||price<0||!Number.isFinite(size)||size<=0) return "Nog geen referentieprijs";
    return new Intl.NumberFormat("nl-NL",{style:"currency",currency:"EUR",minimumFractionDigits:2,maximumFractionDigits:4}).format(price/size)+" / "+e.comparison_unit;
  }
  refreshStockPrice() {
    const target=this.shadowRoot.querySelector(".stock-price-value");
    if(target&&this.stockEditor) target.textContent=this.stockPricePreview(this.stockEditor);
    const e=this.stockEditor;if(!e)return;
    const preview=this.shadowRoot.querySelector(".stock-derived-value");
    if(preview) preview.textContent=this.stockDerivedPreview(e);
  }
  stockDerivedPreview(e) {
    const q=e.quantity===""?null:Number(e.quantity),pack=Number(e.package_size),portion=Number(e.portion_size);
    const values=[];
    if(q!=null&&Number.isFinite(q)&&q>=0&&pack>0)values.push(stockFmt(q/pack,2)+" "+unitLabel(e.package_unit,q/pack)+" equivalent");
    if(q!=null&&Number.isFinite(q)&&q>=0&&portion>0)values.push(Math.floor(q/portion+1e-10)+" hele porties");
    if(portion>0&&pack>0) {
      values.push(stockFmt(pack/portion,2)+" porties per "+e.package_unit);

    }
    return values.join(" · ")||"Vul de voorraad en verpakkingsinhoud in";
  }
  async saveStockEditor() {
    const e=this.stockEditor;if(!e||this.busy)return;
    const physical=PHYSICAL_UNITS[e.unit];
    if(physical){e.comparison_unit=physical[0];e.comparison_size=physical[1];}
    if(e.display_mode==="portions"&&e.portion_size===""){this.error="Vul een portiegrootte in of kies een andere hoofdweergave";this.render();return;}
    const valid=(v,min=0,places=3,max=1000000)=>String(v).trim()!==""&&Number.isFinite(Number(v))&&Number(v)>=min&&Number(v)<=max&&Math.abs(Number(v)*10**places-Math.round(Number(v)*10**places))<0.00001;
    if((e.quantity!==""&&!valid(e.quantity))||!valid(e.minimum)||!valid(e.step,0.001)||!valid(e.package_size,0.001)||!valid(e.comparison_size,0.001)||
       (e.portion_size!==""&&!valid(e.portion_size,0.001))||(e.target_quantity!==""&&!valid(e.target_quantity))||![e.unit,e.category,e.package_unit,e.comparison_unit,e.comparison_group].every(v=>String(v).trim())){
      this.error="Controleer de aantallen, stapgrootte en eenheden";this.render();return;
    }
    if(!e.new_name.trim()){this.error="Vul een voorraadartikelnaam in";this.render();return;}
    const ok=await this.call("set_stock",{name:e.name,new_name:e.new_name.trim(),quantity:e.quantity===""?null:Number(e.quantity),unit:e.unit,minimum:Number(e.minimum),category:e.category,
      step:Number(e.step),package_size:Number(e.package_size),package_unit:e.package_unit,
      comparison_size:Number(e.comparison_size),comparison_unit:e.comparison_unit,comparison_group:e.comparison_group,
      portion_size:e.portion_size===""?null:Number(e.portion_size),display_mode:e.display_mode,
      target_quantity:e.target_quantity===""?null:Number(e.target_quantity),minimum_locked:e.minimum_locked,storage_location:e.storage_location||null});
    if(ok){this.stockEditor=null;this.render();}
  }
  requestDelete(kind,id,record) {
    this.deleteConfirm={kind,id,name:record.name||id,quantity:record.quantity,unit:record.unit};
    this.error="";this.render();
  }
  async confirmDelete(){
    const d=this.deleteConfirm;if(!d||this.busy)return;
    const ok=d.kind==="product"?await this.call("delete_product",{product_id:d.id,expected_name:d.name}):await this.call("delete_stock",{name:d.id,confirm:true,expected_quantity:d.quantity??null,expected_unit:d.unit});
    if(ok){this.deleteConfirm=null;this.stockEditor=null;this.productEditor=null;this.libraryAdd=null;this.marketForm=null;this.render();}
  }
  renderDeleteConfirm(body){
    const d=this.deleteConfirm;
    const results=this.node("div",undefined,"popup-results");
    const box=this.node("div",undefined,"delete-confirm");
    box.append(this.node("div",d.name,"title"));
    if(d.kind==="product")box.append(this.node("div","Dit specifieke product en zijn kassabonbenamingen worden verwijderd. De gekoppelde voorraad en andere producten blijven bestaan."));
    else box.append(this.node("div","Actuele voorraad: "+(d.quantity==null?"onbekend":stockFmt(d.quantity)+" "+d.unit)),this.node("div","Dit voorraadartikel wordt verwijderd. Gekoppelde producten blijven in de bibliotheek zonder voorraadkoppeling. Voorraadverwijzingen in recepten en toekomstige maaltijden worden losgekoppeld."));
    box.append(this.node("div","Deze verwijdering kun je niet ongedaan maken.","small warn"));results.append(box);body.append(results);
  }
  renderStockEditor(card) {
    const e=this.stockEditor;
    card.append(this.node("div",e.name,"title"));
    const section=(title,desc)=>{
      const s=this.node("section",undefined,"stock-edit-section");
      s.append(this.node("div",title,"stock-edit-heading"),this.node("div",desc,"small"));
      const grid=this.node("div",undefined,"stock-edit-grid");s.append(grid);card.append(s);return grid;
    };
    const field=(parent,label,key,options={})=>{
      const wrap=this.node("label",undefined,"stock-edit-field"+(options.wide?" wide":""));
      wrap.append(this.node("span",label,"stock-edit-label"));
      const input=this.node(options.choices?"select":options.multiline?"textarea":"input");
      input.setAttribute("aria-label",label);input.disabled=this.busy||Boolean(options.disabled);
      if(options.choices){
        const values=[...options.choices];
        if(e[key]&&!values.includes(e[key])) values.unshift(e[key]);
        for(const value of values){
          const opt=this.node("option",options.labels?.[value]||(options.choices.includes(value)?value:value+" (bestaand)"));opt.value=value;
          input.append(opt);
        }
        input.value=e[key];
        input.onchange=event=>{
          e[key]=event.currentTarget.value;
          if(key==="kind"){
            const allowed=e.kind==="weight"?["g","kg"]:e.kind==="volume"?["ml","liter"]:COUNT_UNITS;
            if(!allowed.includes(e.unit))e.unit=allowed[0];
            const physical=PHYSICAL_UNITS[e.unit];
            e.comparison_unit=physical?.[0]||(e.kind==="content"?"liter":"stuk");e.comparison_size=physical?.[1]||1;
          }
          if(key==="unit"){
            const physical=PHYSICAL_UNITS[e.unit];
            e.comparison_unit=physical?.[0]||(e.kind==="content"?e.comparison_unit:"stuk");e.comparison_size=physical?.[1]||1;
          }
          if(key==="comparison_unit"&&e.comparison_unit==="stuk") e.comparison_size=1;
          this.render();
        };
      } else {
        if(options.multiline)input.rows=3;else input.type=options.type||"text";input.value=e[key];
        if(input.type==="number"){input.min=String(options.min??0);input.max=String(options.max??1000000);input.step=options.step||"0.001";input.inputMode="decimal";}
        else {input.maxLength=options.maxLength||100;if(options.list)input.setAttribute("list",options.list);}
        if(options.placeholder) input.placeholder=options.placeholder;
        input.oninput=event=>{e[key]=event.currentTarget.value;this.refreshStockPrice();};
      }
      wrap.append(input);if(options.help)wrap.append(this.node("span",options.help,"small"));
      parent.append(wrap);return input;
    };
    const number={type:"number"};
    const stock=section("1. Voorraad","Hoeveel heb je en hoeveel pak je per keer?");
    field(stock,"Naam voorraadartikel","new_name",{wide:true,maxLength:100,help:"Hernoemen verandert geen voorraadhoeveelheid; samenvoegen is niet mogelijk."});
    field(stock,"Producttype","kind",{choices:Object.keys(STOCK_KIND),labels:STOCK_KIND,wide:true});
    const allowed=e.kind==="weight"?["g","kg"]:e.kind==="volume"?["ml","liter"]:COUNT_UNITS;
    field(stock,"Voorraadeenheid","unit",{choices:allowed});
    field(stock,"Huidige voorraad ("+e.unit+")","quantity",{...number,placeholder:"Onbekend"});
    field(stock,"Per tik ("+e.unit+")","step",{...number,min:0.001});
    field(stock,"Minimum ("+e.unit+")","minimum",number);
    field(stock,"Gewenste voorraad ("+e.unit+")","target_quantity",{...number,placeholder:"Optioneel"});
    const lock=this.node("label",undefined,"row stock-lock wide");
    const check=this.node("input");check.type="checkbox";check.checked=e.minimum_locked;check.disabled=this.busy;check.setAttribute("aria-label","Vaste minimumvoorraad");check.onchange=ev=>{e.minimum_locked=ev.currentTarget.checked;};
    lock.append(check,this.node("span","Vaste minimumvoorraad (niet verlagen bij evaluatie)"));stock.append(lock);
    field(stock,"Portiegrootte ("+e.unit+")","portion_size",{...number,min:0.001,placeholder:"Optioneel"});
    field(stock,"Hoofdweergave","display_mode",{choices:Object.keys(STOCK_DISPLAY),labels:STOCK_DISPLAY});
    field(stock,"Categorie","category",{choices:homeCategoryNames(this._state?.attributes||{}),wide:true});
    field(stock,"Opslaglocatie","storage_location",{choices:["",...storageLocations(this._state?.attributes)],labels:{"":"Niet toegewezen"},wide:true});
    const options=this.node("datalist");options.id="stock-categories";
    const categories=new Set(["Droge voorraad","Potten & blikken","Sauzen & kruiden","Dranken","Snacks","Diepvries","Huishouden","Baby","Vers","Overig",
      ...Object.values(this._state?.attributes?.stock||{}).map(x=>x.category).filter(Boolean)]);
    for(const category of categories){const opt=this.node("option");opt.value=category;options.append(opt);}
    stock.append(options);
    if(e.unit!==e.originalUnit) card.append(this.node("div","Eenheid gewijzigd: controleer voorraad, stap, minimum, doel, portie en verpakking. Omrekeningen van gekoppelde producten worden gewist en moeten opnieuw worden bevestigd.","small warn"));
    const pack=section("2. Referentieverpakking","Voor de voorraadweergave en handmatig aanvullen. Specifieke producten staan in de bibliotheek.");
    field(pack,"Verpakkingstype","package_unit",{choices:PACK_UNITS});
    field(pack,stockPackageLabel(e),"package_size",{...number,min:0.001});

    const compare=section("3. Inhoudsweergave","Optionele referentie-inhoud voor de voorraadweergave.");
    const physical=PHYSICAL_UNITS[e.unit];
    if(physical) {
      e.comparison_unit=physical[0];e.comparison_size=physical[1];
      compare.append(this.node("div","Vergelijking automatisch per "+physical[0]+".","small wide"));
    } else if(e.kind==="content") {
      field(compare,"Vergelijk op","comparison_unit",{choices:["kg","liter"]});
      field(compare,"Inhoud per "+e.unit+" ("+e.comparison_unit+")","comparison_size",{...number,min:0.001});
    } else if(e.comparison_unit!=="stuk"&&e.comparison_unit!==e.unit) {
      field(compare,"Vergelijk op","comparison_unit",{choices:COMPARISON_UNITS});
      field(compare,"Inhoud per "+e.unit+" ("+e.comparison_unit+")","comparison_size",{...number,min:0.001});
    } else {
      compare.append(this.node("div","Vergelijking per "+e.unit+".","small wide"));
    }

    const derived=this.node("div",this.stockDerivedPreview(e),"stock-derived-value small");
    card.append(derived);
    const linked=Object.entries(this._state?.attributes?.products||{}).filter(([,p])=>p.stock_name===e.name);
    const section4=section("Gekoppelde producten","Productvarianten en kassabonbenamingen beheer je in de bibliotheek.");
    section4.append(this.node("div",linked.length?linked.map(([,p])=>p.name).join(" · "):"Geen gekoppelde producten","small wide"));
    section4.append(this.button("Gekoppelde producten bekijken",()=>{this.manageView="products";this.popupMode="manage";this.stockQuery=e.name;this.stockEditor=null;this.error="";this.render();},false,"full wide"));
    const existing=this._state?.attributes?.stock?.[e.name];
    if(existing){const del=this.button("Voorraadartikel verwijderen",()=>this.requestDelete("stock",e.name,existing),false,"danger full");card.append(del);}
  }

  stockGroups(stock) {
    const groups=new Map();
    for(const [name,raw] of Object.entries(stock||{})){
      const record=typeof raw==="object"&&raw!==null?raw:{quantity:raw==="out"?0:null,unit:"verpakking",minimum:1};
      const category=record.category||"Overig";
      if(!groups.has(category)) groups.set(category,[]);
      groups.get(category).push([name,record]);
    }
    return [...groups].sort(([a],[b])=>homeCategoryRank(this._state?.attributes||{},a)-homeCategoryRank(this._state?.attributes||{},b)||a.localeCompare(b,"nl")).map(([category,items])=>[category,items.sort(([a],[b])=>a.localeCompare(b,"nl"))]);
  }
  categoryMeta(name) {return centralCategoryMeta(this._state?.attributes||{},name);}
  stopCellarTimer(){if(this.cellarTimer!==null)clearTimeout(this.cellarTimer);this.cellarTimer=null;}
  touchCellar(){
    if(!this.autoCellar)return;
    this.stopCellarTimer();
    const seconds=this.autoDoorTimeout;
    if(seconds>0)this.cellarTimer=setTimeout(()=>{if(!this.autoCellar)return;if(this.busy){this.touchCellar();return;}this.closePopup();},seconds*1000);
  }
  observeCellar(hass){
    if(!this.isConnected||document.visibilityState==="hidden"){this.cellarObservation.clear();return;}
    const rules=effectiveDoorTriggers(this.config,this._state?.attributes?.cellar_popup);
    const next=new Map();let matched=null;
    for(const rule of rules){
      const {enabled,entity,userId,userName,location,minOpen}=rule;
      const allowed=Boolean(enabled&&storageLocations(this._state?.attributes).includes(location)&&entity.startsWith("binary_sensor.")&&(userId?hass.user?.id===userId:userName&&hass.user?.name===userName));
      if(!allowed)continue;
      const state=hass.states[entity];
      if(!state||!["on","off"].includes(state.state))continue;
      const key=doorTriggerKey(rule),current={state:state.state,changed:Date.parse(state.last_changed)};
      next.set(key,current);
      if(!matched&&doorCloseObserved(this.cellarObservation.get(key),current,minOpen,Date.now()))matched=rule;
    }
    this.cellarObservation=next;
    if(!matched||this.popup||this.busy||this.edit||this.swapSelection||!this._state?.attributes?.today)return;
    this.openPopup("stock","all",matched.location,true,matched.timeout);
  }
  openRecipeCatalog(){
    this.recipeId=null;this.recipeDetail=null;this.recipeQuery="";this.recipeFromCatalog=true;this.recipeRequest=(this.recipeRequest||0)+1;
    this.openPopup("recipe");
  }
  async openRecipe(id,fromCatalog=false,plannedDate=null){
    if(!id||this.busy)return;
    const token=this.recipeRequest=(this.recipeRequest||0)+1;
    this.recipeEditor=null;this.recipeServings=null;this.recipePlannedDate=plannedDate;this.scheduleServings=null;this.scheduleFrozen=0;this.scheduleFromFreezer=false;
    this.recipeId=id;this.recipeDetail=null;this.recipeFromCatalog=fromCatalog;this.recipeLoading=true;this.recipeError="";this.scheduleDate="";this.scheduleNotice="";this.scheduleOpen=false;
    if(this.popup!=="recipe")this.openPopup("recipe");else this.render();
    try{
      const response=await this._hass.callWS({type:"call_service",domain:"eetplanning",service:"get_recipe",service_data:{payload:{recipe_id:id}},return_response:true});
      const detail=response.response||response;
      if(detail.recipe_id!==id)throw Error("Onverwacht antwoord");
      if(this.recipeRequest===token&&this.popup==="recipe"){this.recipeDetail=detail;const planned=this._state?.attributes?.schedule?.[plannedDate];this.recipeServings=planned?.servings!=null?planned.servings+(planned.planned_freezer_portions||0):detail.base_servings??null;}
    }catch(e){if(this.recipeRequest===token&&this.popup==="recipe")this.recipeError=e.message||String(e);}
    finally{if(this.recipeRequest===token&&this.popup==="recipe"){this.recipeLoading=false;this.render();}}
  }
  recipeButton(id,label="Gerecht bekijken",plannedDate=null){
    const b=this.button("",()=>this.openRecipe(id,false,plannedDate),false,"back recipe-open");
    b.append(this.icon("book-open-variant"),this.node("span",label));b.setAttribute("aria-label",label);return b;
  }
  renderRecipeCatalog(body,a){
    const container=this.node("div",undefined,"recipe-catalog");
    const filters=this.node("div",undefined,"recipe-list-controls");
    const searchRow=this.node("div",undefined,"row recipe-search-row");
    const search=this.node("input",undefined,"spacer");search.type="search";search.placeholder="Zoek gerecht…";search.value=this.recipeQuery||"";search.setAttribute("aria-label","Zoek gerecht");
    const rating=this.node("select");rating.setAttribute("aria-label","Minimumbeoordeling");
    for(const [value,label] of RECIPE_RATING_FILTERS){const opt=this.node("option",value?label:"Alle sterren");opt.value=value;rating.append(opt);}rating.value=this.recipeRating||"";
    searchRow.append(search,rating);filters.append(searchRow);
    const sort=this.recipeSort||"rating";
    const sortBar=this.node("div",undefined,"recipe-sort-bar");
    sortBar.setAttribute("aria-label","Sortering recepten");
    for(const [key,label,icon] of [["rating","Waardering","star"],["name","A–Z","sort-alphabetical-ascending"],["recent","Laatst gegeten","history"],["freezer","Vriezer","snowflake"],["time","Bereidingstijd","clock-outline"]]){
      const selected=sort===key,b=this.button("",()=>{if(selected)this.recipeSortReverse=!this.recipeSortReverse;else{this.recipeSort=key;this.recipeSortReverse=false;}this.render();},false,"recipe-sort-button"+(selected?" active":""));
      b.append(this.icon(icon),this.node("span",label));if(selected){const reverse=Boolean(this.recipeSortReverse);b.append(this.icon(reverse?"arrow-up":"arrow-down","sort-direction"));}
      b.setAttribute("aria-pressed",String(selected));b.title=selected?"Tik opnieuw om de sorteervolgorde om te keren":label;sortBar.append(b);
    }filters.append(sortBar);
    const categories=[...new Set((a.recipe_catalog||[]).map(r=>r.category||"overig"))].sort((a,b)=>a.localeCompare(b,"nl"));
    if(!categories.includes(this.recipeCategory))this.recipeCategory="";
    const categoryBar=this.node("div",undefined,"recipe-category-bar");
    categoryBar.setAttribute("aria-label","Receptcategorieën");
    const labels={"AVG ovenaardappelen":"AVG · oven","AVG overig":"AVG", "stamppot/ovenschotel":"Stamppot & oven"};
    for(const value of ["",...categories]){
      const active=(this.recipeCategory||"")===value;
      const b=this.button(value?(labels[value]||value.charAt(0).toUpperCase()+value.slice(1)):"Alle",()=>{this.recipeCategory=value;this.render();},false,"recipe-category-button"+(active?" active":""));
      b.setAttribute("aria-pressed",String(active));categoryBar.append(b);
    }filters.append(categoryBar);
    const freezerBar=this.node("div",undefined,"recipe-freezer-toolbar");
    const available=(a.freezer||[]).reduce((sum,b)=>sum+(b.available_portions??b.portions),0),total=(a.freezer||[]).reduce((sum,b)=>sum+b.portions,0);
    const filter=this.button("",()=>{this.recipeFreezerOnly=!this.recipeFreezerOnly;this.render();},false,"back"+(this.recipeFreezerOnly?" active":""));filter.append(this.icon("snowflake"),this.node("span","Uit vriezer · "+available+" vrij"));filter.setAttribute("aria-pressed",String(Boolean(this.recipeFreezerOnly)));
    const group=this.button("",()=>{this.recipeGrouped=this.recipeGrouped===false;this.render();},false,"back"+(this.recipeGrouped!==false?" active":""));group.append(this.icon("format-list-group"),this.node("span","Groeperen"));group.setAttribute("aria-pressed",String(this.recipeGrouped!==false));
    const manage=this.button("Vriezer beheren · "+total,()=>this.openPopup("freezer"),false,"back");
    freezerBar.append(filter,group,manage);
    const frequency=this.node("label",undefined,"recipe-frequency-preference");
    frequency.append(this.node("span","Gegeten in","small"));
    const period=this.node("select");period.setAttribute("aria-label","Periode eetfrequentie");
    for(const months of ["1","3","6"]){const option=this.node("option",months+(months==="1"?" maand":" maanden"));option.value=months;period.append(option);}
    period.value=this.recipeFrequencyPeriod();
    period.onchange=ev=>{this.recipeFrequencyMonths=ev.currentTarget.value;try{localStorage.setItem("eetplanning.recipeFrequencyMonths",this.recipeFrequencyMonths);}catch(e){}this.render();};
    frequency.append(period);freezerBar.append(frequency);filters.append(freezerBar);
    const list=this.node("div",undefined,"recipe-list");container.append(filters,list);body.append(container);
    const update=(target)=>{const live=target?.closest(".recipe-catalog")?.querySelector(".recipe-list")||list;this.fillRecipeCatalog(live,a);};
    search.oninput=ev=>{this.recipeQuery=ev.currentTarget.value;update(ev.currentTarget);};
    rating.onchange=ev=>{this.recipeRating=ev.currentTarget.value;update(ev.currentTarget);};
    this.fillRecipeCatalog(list,a);
  }
  recipeFrequencyPeriod(){
    if(!this.recipeFrequencyMonths){try{this.recipeFrequencyMonths=localStorage.getItem("eetplanning.recipeFrequencyMonths");}catch(e){}}
    if(!["1","3","6"].includes(this.recipeFrequencyMonths))this.recipeFrequencyMonths="3";
    return this.recipeFrequencyMonths;
  }
  fillRecipeCatalog(list,a){
    list.replaceChildren();
    const q=(this.recipeQuery||"").toLocaleLowerCase("nl"),sort=this.recipeSort||"rating",reverse=Boolean(this.recipeSortReverse);
    const counts=new Map();
    for(const batch of a.freezer||[]){const c=counts.get(batch.recipe_id)||{available:0,total:0,expiring:false};c.available+=batch.available_portions??batch.portions;c.total+=batch.portions;c.expiring||=(a.expiring||[]).some(x=>x.batch_id===batch.batch_id);counts.set(batch.recipe_id,c);}
    const count=r=>counts.get(r.recipe_id)||{available:0,total:0,expiring:false};
    const catalog=(a.recipe_catalog||[]).filter(r=>(!this.recipeFreezerOnly||count(r).available>0)&&[r.name,r.category].filter(Boolean).join(" ").toLocaleLowerCase("nl").includes(q)&&(!this.recipeCategory||(r.category||"overig")===this.recipeCategory)&&recipeRatingMatches(r.rating,this.recipeRating));
    const compare=(x,y)=>{
      let c=0;
      if(sort==="name")c=x.name.localeCompare(y.name,"nl");
      if(sort==="rating"){if((x.rating==null)!==(y.rating==null))return x.rating==null?1:-1;c=(y.rating||0)-(x.rating||0);}
      if(sort==="recent"){if(!x.last_registered!==!y.last_registered)return x.last_registered?-1:1;c=(y.last_registered||"").localeCompare(x.last_registered||"");}
      if(sort==="freezer")c=count(y).available-count(x).available;
      if(sort==="time"){if((x.preparation_minutes==null)!==(y.preparation_minutes==null))return x.preparation_minutes==null?1:-1;c=(x.preparation_minutes||0)-(y.preparation_minutes||0);}
      return (reverse?-c:c)||x.name.localeCompare(y.name,"nl");
    };
    catalog.sort(compare);
    list.append(this.node("div",catalog.length+" gerechten","small recipe-list-count"));
    const groups=new Map();
    for(const r of catalog){const key=this.recipeGrouped!==false&&!this.recipeCategory?r.category||"overig":"";if(!groups.has(key))groups.set(key,[]);groups.get(key).push(r);}
    // Keep headings predictable: categories alphabetical, sorting within each group.
    const ordered=[...groups].sort(([x],[y])=>x.localeCompare(y,"nl"));
    for(const [category,recipes] of ordered){
      if(category){const heading=this.node("div",undefined,"recipe-group-heading");heading.append(this.node("strong",category.charAt(0).toUpperCase()+category.slice(1)),this.node("span",String(recipes.length),"small"));list.append(heading);}
      for(const r of recipes){
        const row=this.node("div",undefined,"recipe-library-line recipe-overview-row");row.dataset.key=r.recipe_id;
        const button=this.button("",()=>this.openRecipe(r.recipe_id,!this.libraryCard),false,"recipe-catalog-row");
        const info=this.node("div",undefined,"recipe-name-cell");info.append(this.node("strong",r.name));
        if(!category)info.append(this.node("div",r.category||"","small"));
        const c=count(r);if(c.total){const tag=this.node("div",undefined,"recipe-freezer-tag");tag.append(this.icon("snowflake"),this.node("span",c.available+" vrij"+(c.available!==c.total?" / "+c.total:"")+" porties"));if(c.expiring)tag.classList.add("warn");info.append(tag);}
        const rating=this.node("div",undefined,"recipe-rating-cell");const stars=this.ratingSummary(r.rating);if(stars)rating.append(stars);
        const meta=this.node("div",undefined,"recipe-row-meta");
        meta.append(this.node("span",r.last_registered?this.fmt(r.last_registered,true):"Nog niet gegeten","recipe-last-eaten"),this.node("span",r.preparation_minutes!=null?r.preparation_minutes+" min":"— min","recipe-time"));
        const extra=this.node("div",undefined,"recipe-row-extra");
        const months=this.recipeFrequencyPeriod(),value=r.eaten_recently?.[months];
        extra.append(this.node("strong",value==null?"—":String(value)+"×"),this.node("span",months+" mnd","small"));
        extra.title="Gegeten in de afgelopen "+months+" maand"+(months==="1"?"":"en");
        button.append(info,rating,meta,extra);
        const schedule=this.button("",()=>this.openRecipeForSchedule(r.recipe_id),false,"back recipe-plan-icon");schedule.append(this.icon("calendar-plus"));schedule.title="Inplannen";schedule.setAttribute("aria-label","Inplannen: "+r.name);
        row.append(button,schedule);list.append(row);
      }
    }
    if(!catalog.length)list.append(this.node("div","Geen gerechten gevonden","small"));
  }
  openRecipeForSchedule(id){
    this.openRecipe(id,!this.libraryCard);
    this.scheduleOpen=true;this.scheduleDate=this._state?.attributes?.today?.date||"";this.scheduleServings=null;this.render();
  }
  initSchedule(r,a,when){
    const old=a.schedule?.[when];const same=old?.plan_identity?.recipe_id===r.recipe_id;
    this.scheduleServings=same&&old.servings!=null?old.servings:r.base_servings||2;
    this.scheduleFrozen=same?old.planned_freezer_portions||0:0;
    this.scheduleFromFreezer=same&&Boolean(old.from_freezer);
    this.scheduleExtras=new Map(Object.entries(same&&old.from_freezer?old.stock_amounts||{}:{}).map(([name,quantity])=>[name,String(quantity)]));this.scheduleExtraPick="";
  }
  renderFreezerExtras(box,a){
    const extras=this.scheduleExtras||(this.scheduleExtras=new Map()),stock=a.stock||{};
    const section=this.node("section",undefined,"recipe-section recipe-extra-section");
    section.append(this.node("h3","Aanvullende ingrediënten"),this.node("div","Bijvoorbeeld rookworst bij een ingevroren stamppot. Alleen deze extra artikelen worden nog afgeboekt.","small"));
    for(const [name,value] of extras){
      const record=stock[name];
      const row=this.node("div",undefined,"row recipe-extra-row");row.dataset.key=name;
      const label=this.node("div",undefined,"spacer");label.append(this.node("strong",name),this.node("div",record?.quantity==null?"Voorraad onbekend":"Voorraad: "+stockFmt(record.quantity)+" "+record.unit,"small"));
      const input=this.node("input");input.type="number";input.min="0.001";input.step="0.001";input.value=value;input.setAttribute("aria-label","Benodigd "+name);input.oninput=ev=>{extras.set(name,ev.currentTarget.value);};
      const step=Number(record?.step)||1;
      const adjust=delta=>{const amount=Math.max(0.001,Math.min(1000000,Math.round(((Number(extras.get(name))||0)+delta)*1000)/1000));extras.set(name,String(amount));this.render();};
      const minus=this.button("−",()=>adjust(-step),false,"step");minus.setAttribute("aria-label","Minder "+name);
      const plus=this.button("+",()=>adjust(step),false,"step");plus.setAttribute("aria-label","Meer "+name);
      const remove=this.button("×",()=>{extras.delete(name);this.render();},false,"step");remove.setAttribute("aria-label","Verwijder "+name);
      row.append(label,minus,input,plus,this.node("span",record?.unit||"","small"),remove);section.append(row);
    }
    const row=this.node("div",undefined,"row");
    const select=this.node("select",undefined,"spacer");select.setAttribute("aria-label","Extra voorraadartikel");
    for(const name of ["",...Object.keys(stock).filter(n=>!extras.has(n)).sort((a,b)=>a.localeCompare(b,"nl"))]){const opt=this.node("option",name||"Extra artikel kiezen…");opt.value=name;select.append(opt);}
    select.value=this.scheduleExtraPick||"";
    const add=this.button("+",()=>{const name=this.scheduleExtraPick;if(!stock[name]||extras.has(name))return;extras.set(name,String(stock[name].step||1));this.scheduleExtraPick="";this.render();},!select.value,"step");
    select.onchange=ev=>{this.scheduleExtraPick=ev.currentTarget.value;const b=ev.currentTarget.parentElement?.querySelector("button");if(b)b.disabled=!this.scheduleExtraPick;};
    row.append(select,add);section.append(row);box.append(section);
  }
  renderSchedule(results,r,a){
    if(this.scheduleNotice)results.append(this.node("div",this.scheduleNotice,"recipe-schedule-notice"));
    if(!this.scheduleOpen){
      const button=this.button(this.recipePlannedDate?"Planning / porties aanpassen":"Inplannen",()=>{this.scheduleOpen=true;this.scheduleDate=this.recipePlannedDate&&this.recipePlannedDate>=a.today.date?this.recipePlannedDate:a.today.date;this.initSchedule(r,a,this.scheduleDate);this.scheduleNotice="";this.error="";this.render();},false,"primary full");
      results.append(button);return;
    }
    const box=this.node("section",undefined,"recipe-section recipe-schedule");
    box.append(this.node("h3","Inplannen"));
    const date=this.node("input");date.type="date";date.min=a.today.date;date.value=this.scheduleDate||a.today.date;date.setAttribute("aria-label","Datum voor dit gerecht");
    date.onchange=ev=>{this.scheduleDate=ev.currentTarget.value;this.initSchedule(r,a,this.scheduleDate||a.today.date);this.error="";this.scheduleNotice="";this.render();};
    box.append(date);
    const chosen=this.scheduleDate||a.today.date;
    const existing=a.schedule?.[chosen]||(chosen===a.today.date&&a.today.name?a.today:null);
    const same=existing?.plan_identity?.recipe_id===r.recipe_id;
    if(this.scheduleServings===null)this.initSchedule(r,a,chosen);
    const own=existing?.from_freezer&&same&&!existing?.freezer_taken?(existing.freezer_allocations||[]).reduce((n,x)=>n+x.portions,0):0;
    const available=(a.freezer||[]).filter(b=>b.recipe_id===r.recipe_id).reduce((n,b)=>n+(b.available_portions??b.portions),0)+own;
    if(available||this.scheduleFromFreezer){const source=this.node("div",undefined,"row");for(const [frozen,label] of [[false,"Vers koken"],[true,"Uit vriezer · "+available]]){const b=this.button(label,()=>{this.scheduleFromFreezer=frozen;if(frozen){this.scheduleFrozen=0;this.scheduleServings=Math.min(this.scheduleServings,Math.max(1,available));}this.render();},frozen&&!available,"spacer "+(this.scheduleFromFreezer===frozen?"primary":"back"));b.setAttribute("aria-pressed",String(this.scheduleFromFreezer===frozen));source.append(b);}box.append(source);}
    const total=this.scheduleServings+this.scheduleFrozen;
    for(const [key,label,min] of (this.scheduleFromFreezer?[["scheduleServings","Porties uit vriezer",1]]:[["scheduleServings","Personen aan tafel",1],["scheduleFrozen","Extra porties invriezen",0]])){
      const row=this.node("div",undefined,"row");
      row.append(this.node("span",label,"spacer"),this.button("−",()=>{this[key]--;this.render();},this[key]<=min,"step"),this.node("strong",String(this[key]),"count"),this.button("+",()=>{this[key]++;this.render();},total>=100||(this.scheduleFromFreezer&&this.scheduleServings>=available),"step"));box.append(row);
    }
    box.append(this.node("strong",(this.scheduleFromFreezer?"Te reserveren: ":"Totaal koken: ")+total+" porties"));
    if(this.scheduleFromFreezer){let left=this.scheduleServings;for(const b of (a.freezer||[]).filter(b=>b.recipe_id===r.recipe_id)){const ownBatch=own?(existing.freezer_allocations||[]).filter(x=>x.batch_id===b.batch_id).reduce((n,x)=>n+x.portions,0):0;const count=Math.min(left,(b.available_portions??b.portions)+ownBatch);if(count>0){box.append(this.node("div",count+" portie(s) · "+b.frozen_on+(b.note?" · "+b.note:""),"small"));left-=count;}if(!left)break;}}
    if(this.scheduleFromFreezer)this.renderFreezerExtras(box,a);
    if(!this.scheduleFromFreezer&&r.base_servings&&r.ingredient_amounts?.length){
      const list=this.node("ul",undefined,"ingredients");
      for(const row of r.ingredient_amounts){
        const q=row.quantity==null?null:row.quantity*(row.scale?total/r.base_servings:1);
        list.append(this.node("li",[q===null?"":stockFmt(q),row.unit||"",row.name].filter(Boolean).join(" ")));
      }
      box.append(list);
    }
    box.append(this.node("div",this.scheduleFromFreezer?"Porties worden gereserveerd, niet afgeboekt. Bij het uit de vriezer halen of registreren worden ze één keer afgeboekt.":"Gekoppelde voorraadartikelen worden na het plannen omgerekend. Niet gekoppelde ingrediënten zelf controleren.","small"));
    const blocked=chosen<a.today.date||existing?.done||existing?.started;
    box.append(this.node("div",existing?.name?"Nu gepland: "+existing.name:"Nog niets gepland op deze datum","small"));
    if(blocked)box.append(this.node("div","Deze maaltijd is al voorbereid of geregistreerd, of de datum is verstreken.","warn"));
    else if(existing?.name&&!same)box.append(this.node("div","Door te bevestigen vervang je het bestaande gerecht. Er wordt geen voorraad aangepast.","small"));
    const row=this.node("div",undefined,"row");
    row.append(this.button("Annuleren",()=>{this.scheduleOpen=false;this.error="";this.render();},false,"back spacer"),this.button(same?"Porties opslaan":existing?.name?"Vervangen":"Inplannen",()=>this.saveSchedule(r,chosen,existing),Boolean(blocked||total>100||(this.scheduleFromFreezer&&this.scheduleServings>available)),"primary spacer"));
    box.append(row);results.append(box);
  }
  async saveSchedule(r,when,existing){
    const extraFields={};
    if(this.scheduleFromFreezer){const amounts={};for(const [name,raw] of this.scheduleExtras||[]){const amount=Number(raw);if(!this._state?.attributes?.stock?.[name]||!Number.isFinite(amount)||amount<=0||amount>1000000||Math.abs(amount*1000-Math.round(amount*1000))>0.00001){this.error="Controleer aanvullend ingrediënt: "+name;this.render();return;}amounts[name]=amount;}extraFields.stock_amounts=amounts;extraFields.expected_stock_amounts=existing?.stock_amounts||{};}
    const ok=await this.call("schedule_recipe",{...extraFields,recipe_id:r.recipe_id,date:when,expected:existing?.plan_identity??null,expected_portions:{servings:existing?.servings??null,planned_freezer_portions:existing?.planned_freezer_portions??0},servings:this.scheduleServings,planned_freezer_portions:this.scheduleFromFreezer?0:this.scheduleFrozen,from_freezer:this.scheduleFromFreezer,replace:Boolean(existing?.name)});
    if(ok){this.recipePlannedDate=when;this.recipeServings=this.scheduleServings+this.scheduleFrozen;this.scheduleOpen=false;this.scheduleNotice="✓ Ingepland op "+this.fmt(when)+" · "+this.recipeServings+" porties";this.render();}
  }
  beginRecipeEdit(r){
    this.recipeEditor={preparation_minutes:r.preparation_minutes??"",base_servings:r.base_servings??"",rows:(r.ingredient_amounts?.length?r.ingredient_amounts:r.ingredients.map(name=>({name,quantity:null,unit:null,scale:true}))).map(row=>({...row,quantity:row.quantity??"",unit:row.unit||""})),instructions:(r.instructions||[]).join("\n")};
    this.error="";this.render();
  }
  async saveRecipeEdit(){
    const e=this.recipeEditor,r=this.recipeDetail;if(!e||!r||this.busy)return;
    const minutes=e.preparation_minutes===""?null:Number(e.preparation_minutes);
    if(minutes!==null&&(!Number.isInteger(minutes)||minutes<1||minutes>1440)){this.error="Bereidingstijd: vul 1 tot 1440 minuten in, of laat leeg.";this.render();return;}
    const base=e.base_servings===""?null:Number(e.base_servings);
    if(base!==null&&(!Number.isInteger(base)||base<1||base>100)){this.error="Kies een basis voor 1 tot 100 personen.";this.render();return;}
    const rows=[];
    for(const row of e.rows){
      const name=row.name.trim(),quantity=row.quantity===""?null:Number(row.quantity);
      if(!name||quantity!==null&&(!Number.isFinite(quantity)||quantity<=0||quantity>1000000||Math.abs(quantity*1000-Math.round(quantity*1000))>0.00001)){this.error="Controleer de ingrediëntnamen en hoeveelheden.";this.render();return;}
      if(quantity!==null&&row.scale&&base===null){this.error="Vul het aantal personen van het basisrecept in.";this.render();return;}
      rows.push({name,quantity,unit:row.unit.trim()||null,scale:row.scale,stock_name:row.stock_name||null,product_id:row.product_id||null,alternative_product_ids:[...new Set(row.alternative_product_ids||[])].filter(id=>id!==row.product_id)});
    }
    const instructions=e.instructions.split("\n").map(x=>x.trim()).filter(Boolean);
    if(await this.call("upsert_recipe",{recipe_id:r.recipe_id,preparation_minutes:minutes,base_servings:base,ingredient_amounts:rows,ingredients:[],instructions})){
      this.recipeEditor=null;await this.openRecipe(r.recipe_id,this.recipeFromCatalog,this.recipePlannedDate);
    }
  }
  renderRecipeEditor(results){
    const e=this.recipeEditor;
    results.append(this.node("div","Recept bewerken","title"),this.node("div","Hoeveelheden horen bij het basisrecept. Niet-meeschalende ingrediënten houden dezelfde hoeveelheid.","small"));
    const base=this.node("label",undefined,"stock-edit-field");
    base.append(this.node("span","Basisrecept voor (personen)"));
    const people=this.node("input");people.type="number";people.min="1";people.max="100";people.step="1";people.value=e.base_servings;people.placeholder="Nog onbekend";people.setAttribute("aria-label","Basisrecept personen");people.oninput=ev=>{e.base_servings=ev.currentTarget.value;};base.append(people);results.append(base);
    const timing=this.node("label",undefined,"stock-edit-field");timing.append(this.node("span","Totale bereidingstijd (minuten)"));const minutes=this.node("input");minutes.type="number";minutes.min="1";minutes.max="1440";minutes.step="1";minutes.value=e.preparation_minutes;minutes.placeholder="Nog onbekend";minutes.setAttribute("aria-label","Totale bereidingstijd");minutes.oninput=ev=>{e.preparation_minutes=ev.currentTarget.value;};timing.append(minutes);results.append(timing);
    e.rows.forEach((row,i)=>{
      const box=this.node("div",undefined,"recipe-edit-row");box.dataset.key=String(i);
      const name=this.node("input");name.value=row.name;name.maxLength=500;name.placeholder="Ingrediënt";name.setAttribute("aria-label","Ingrediënt "+(i+1));name.oninput=ev=>{row.name=ev.currentTarget.value;};
      const del=this.button("×",()=>{e.rows.splice(i,1);this.render();},false,"step");del.setAttribute("aria-label","Ingrediënt "+(i+1)+" verwijderen");
      const top=this.node("div",undefined,"row");name.className="spacer";top.append(name,del);box.append(top);
      const fields=this.node("div",undefined,"recipe-quantity-fields");
      const amount=this.node("input");amount.type="number";amount.min="0.001";amount.step="0.001";amount.max="1000000";amount.placeholder="Hoeveelheid";amount.value=row.quantity;amount.setAttribute("aria-label","Hoeveelheid ingrediënt "+(i+1));amount.oninput=ev=>{row.quantity=ev.currentTarget.value;};
      const unit=this.node("input");unit.placeholder="g, ml, stuks…";unit.maxLength=32;unit.value=row.unit;unit.setAttribute("aria-label","Eenheid ingrediënt "+(i+1));unit.oninput=ev=>{row.unit=ev.currentTarget.value;};
      const scale=this.node("label",undefined,"row");const check=this.node("input");check.type="checkbox";check.checked=row.scale;check.onchange=ev=>{row.scale=ev.currentTarget.checked;};scale.append(check,this.node("span","Meeschalen","small"));fields.append(amount,unit,scale);
      const stockLink=this.node("select",undefined,"recipe-stock-link");stockLink.setAttribute("aria-label","Voorraadartikel ingrediënt "+(i+1));
      const stock=this._state?.attributes?.stock||{};
      const names=Object.keys(stock).sort((a,b)=>homeCategoryRank(this._state?.attributes||{},stock[a].category||"Overig")-homeCategoryRank(this._state?.attributes||{},stock[b].category||"Overig")||a.localeCompare(b,"nl"));
      for(const n of ["",...names]){const opt=this.node("option",n||"Geen voorraadkoppeling");opt.value=n;stockLink.append(opt);}stockLink.value=names.includes(row.stock_name)?row.stock_name:"";stockLink.onchange=ev=>{row.stock_name=ev.currentTarget.value;};fields.append(stockLink);
      box.append(fields);
      const products=this._state?.attributes?.products||{};
      const productLabel=id=>{const p=products[id];return p?[p.name,p.brand,p.product_text,p.package_size!=null?[stockFmt(p.package_size),p.unit].filter(Boolean).join(" "):null].filter(Boolean).join(" · "):"Onbekend product ("+id+")";};
      const ids=Object.keys(products).sort((a,b)=>homeCategoryRank(this._state?.attributes||{},products[a].category||"Overig")-homeCategoryRank(this._state?.attributes||{},products[b].category||"Overig")||productLabel(a).localeCompare(productLabel(b),"nl"));
      const productFields=this.node("div",undefined,"recipe-product-fields");
      const primary=this.node("label",undefined,"stock-edit-field");primary.append(this.node("span","Voorkeursproduct (optioneel)"));
      const select=this.node("select");select.setAttribute("aria-label","Voorkeursproduct ingrediënt "+(i+1));
      for(const id of ["",...new Set([...ids,...(row.product_id?[row.product_id]:[])])]){const opt=this.node("option",id?productLabel(id):"Geen productkoppeling");opt.value=id;select.append(opt);}
      select.value=row.product_id||"";select.onchange=ev=>{row.product_id=ev.currentTarget.value||null;row.alternative_product_ids=(row.alternative_product_ids||[]).filter(id=>id!==row.product_id);this.render();};primary.append(select);productFields.append(primary);
      const alternatives=row.alternative_product_ids||[];
      if(alternatives.length)productFields.append(this.node("div","Alternatieve producten","small"));
      for(const id of alternatives){
        const line=this.node("div",undefined,"row"),label=this.node("span",productLabel(id),"spacer");
        const remove=this.button("×",()=>{row.alternative_product_ids=(row.alternative_product_ids||[]).filter(x=>x!==id);this.render();},false,"step");remove.setAttribute("aria-label","Alternatief verwijderen: "+productLabel(id));line.append(label,remove);productFields.append(line);
      }
      const available=ids.filter(id=>id!==row.product_id&&!alternatives.includes(id));
      if(available.length&&alternatives.length<30){
        const add=this.node("select");add.setAttribute("aria-label","Alternatief toevoegen voor ingrediënt "+(i+1));
        for(const id of ["",...available]){const opt=this.node("option",id?productLabel(id):"+ Alternatief product toevoegen");opt.value=id;add.append(opt);}
        add.onchange=ev=>{const id=ev.currentTarget.value;if(id){row.alternative_product_ids=[...(row.alternative_product_ids||[]),id];this.render();}};productFields.append(add);
      }
      box.append(productFields);results.append(box);
    });
    results.append(this.button("+ Ingrediënt toevoegen",()=>{e.rows.push({name:"",quantity:"",unit:"",scale:true});this.render();},e.rows.length>=100,"back full"));
    const label=this.node("label",undefined,"stock-edit-field");label.append(this.node("span","Bereiding (één stap per regel)"));const instructions=this.node("textarea");instructions.rows=5;instructions.value=e.instructions;instructions.setAttribute("aria-label","Bereidingsinstructies");instructions.oninput=ev=>{e.instructions=ev.currentTarget.value;};label.append(instructions);results.append(label);
  }
  renderRecipeIngredients(results,r){
    const box=this.node("section",undefined,"recipe-section");box.append(this.node("h3","Ingrediënten"));
    const rows=r.ingredient_amounts||[],base=r.base_servings;
    if(base){
      const row=this.node("div",undefined,"row recipe-servings");
      const n=this.recipeServings||base;
      const label=this.node("div",undefined,"spacer");label.append(this.node("strong","Voor "+n+" "+(n===1?"persoon":"personen")),this.node("div","Basisrecept: "+base+" personen","small"));
      row.append(label,this.button("−",()=>{this.recipeServings=n-1;this.render();},n<=1,"step"),this.button("+",()=>{this.recipeServings=n+1;this.render();},n>=100,"step"));box.append(row);
    }
    if(rows.length){
      const list=this.node("ul");
      for(const row of rows){
        const quantity=row.quantity==null?null:row.quantity*(row.scale&&base?(this.recipeServings||base)/base:1);
        const text=[quantity===null?"":stockFmt(quantity),row.unit||"",row.name].filter(Boolean).join(" ");
        const item=this.node("li",text+(row.scale===false&&quantity!==null?" (vast)":""));
        const products=this._state?.attributes?.products||{},label=id=>products[id]?.name||id;
        if(row.product_id)item.append(this.node("div","Product: "+label(row.product_id),"small"));
        if(row.alternative_product_ids?.length)item.append(this.node("div","Alternatieven: "+row.alternative_product_ids.map(label).join(" · "),"small"));
        list.append(item);
      }
      box.append(list);
    }else if(r.ingredients?.length){const list=this.node("ul");for(const item of r.ingredients)list.append(this.node("li",item));box.append(list);box.append(this.node("div","Nog geen afzonderlijke hoeveelheden; bestaande ingrediënten zijn behouden.","small"));}
    else box.append(this.node("div","Nog geen ingrediënten vastgelegd.","small"));
    results.append(box);
  }
  renderRecipePopup(body,a){
    const results=this.node("div",undefined,"popup-results recipe-results");
    if(!this.recipeId){
      this.renderRecipeCatalog(results,a);
    }else if(this.recipeLoading)results.append(this.node("div","Gerecht laden…","small"));
    else if(this.recipeError)results.append(this.node("div",this.recipeError,"warn"),this.button("Opnieuw proberen",()=>this.openRecipe(this.recipeId,this.recipeFromCatalog),false,"back"));
    else if(this.recipeEditor){this.renderRecipeEditor(results);}
    else if(this.recipeDetail){
      const r=this.recipeDetail;
      results.append(this.node("div",r.name,"title"),this.node("div",r.category||"","small"));
      const rating=this.ratingSummary(r.rating);results.append(rating||this.node("div","Nog niet beoordeeld","small"));
      const stats=this.node("div",undefined,"recipe-stats");
      if(r.preparation_minutes!=null){const timing=this.node("div",undefined,"recipe-stat");timing.append(this.node("div","Bereidingstijd","small"),this.node("strong",r.preparation_minutes+" min"));stats.append(timing);}
      for(const [label,value] of [["Geregistreerd",r.times_registered+"×"],["Laatst gegeten",r.last_registered?this.fmt(r.last_registered,true):"Nog niet"],["In de vriezer",r.freezer_portions+" porties"]]){
        const item=this.node("div",undefined,"recipe-stat");item.append(this.node("div",label,"small"),this.node("strong",value));stats.append(item);
      }results.append(stats);
      const frozen=(a.freezer||[]).filter(b=>b.recipe_id===r.recipe_id);
      if(frozen.length){const section=this.node("section",undefined,"recipe-section");section.append(this.node("h3","In de vriezer"));for(const b of frozen){section.append(this.node("div",(b.available_portions??b.portions)+" vrij / "+b.portions+" porties · "+b.frozen_on+(b.note?" · "+b.note:""),"small"));}results.append(section);}
      this.renderSchedule(results,r,a);
      const section=(title,tag,items,empty)=>{
        const box=this.node("section",undefined,"recipe-section");box.append(this.node("h3",title));
        if(items?.length){const list=this.node(tag);for(const item of items)list.append(this.node("li",item));box.append(list);}
        else box.append(this.node("div",empty,"small"));results.append(box);
      };
      this.renderRecipeIngredients(results,r);
      results.append(this.button("Recept bewerken",()=>this.beginRecipeEdit(r),false,"back full"));
      section("Bereiding","ol",r.instructions,"Nog geen bereidingsinstructies vastgelegd.");
      if(r.notes){const box=this.node("section",undefined,"recipe-section");box.append(this.node("h3","Notities"),this.node("div",r.notes,"recipe-notes"));results.append(box);}
      const link=this.link(r.recipe_url);if(link)results.append(link);
      const history=this.node("section",undefined,"recipe-section");history.append(this.node("h3","Historie"));
      if(!r.history?.length)history.append(this.node("div","Nog geen maaltijden geregistreerd.","small"));
      for(const entry of r.history||[]){
        const row=this.node("div",undefined,"recipe-history");
        const label=this.node("div",undefined,"spacer");label.append(this.node("strong",entry.date.split("-").reverse().join("-")),this.node("div",entry.portions_frozen?entry.portions_frozen+" portie(s) ingevroren":"Geen porties ingevroren","small"));
        row.append(label,this.ratingSummary(entry.rating)||this.node("span","Geen beoordeling","small"));history.append(row);
      }
      if(r.times_registered>r.history.length)history.append(this.node("div","Laatste "+r.history.length+" van "+r.times_registered+" registraties","small"));
      results.append(history);
    }
    body.append(results);
  }
  openPopup(kind,mode="all",location="Alle",automatic=false,timeout=60) {
    this.stopCellarTimer();this.autoCellar=automatic;this.autoDoorTimeout=timeout;this.stockLocation=location;
    this.popup=kind==="library"?"stock":kind;this.popupMode=kind==="library"?"manage":mode;this.manageView=kind==="library"?"products":"stock";this.stockQuery="";this.stockCategory="Alle";
    this.stockEditor=null;this.productEditor=null;this.libraryAdd=null;this.marketForm=null;this.marketMessage="";this.deleteConfirm=null;this.popupName="";this.error="";
    this.freezerSession=new Map();this.render();if(kind!=="freezer"&&kind!=="recipe"&&kind!=="registration") this.loadShopping();this.touchCellar();
  }
  closePopup() {
    if(this.busy) return;
    this.stopCellarTimer();this.autoCellar=false;
    if(this.popup==="registration"){this.resetForm();this.mealRegistration=null;}
    this.recipeRequest=(this.recipeRequest||0)+1;this.recipeLoading=false;this.recipeEditor=null;
    this.popup=null;this.stockEditor=null;this.productEditor=null;this.libraryAdd=null;this.marketForm=null;this.marketMessage="";this.deleteConfirm=null;this.error="";this.render();
  }
  locationBar(body){
    const row=this.node("div",undefined,"location-bar");
    for(const [name,label] of [["Alle","Alle"],...storageLocations(this._state?.attributes).map(n=>[n,n]),["unknown","Onbekend"]]){
      const selected=this.stockLocation===name;
      const b=this.button(label,()=>{this.stockLocation=name;this.stockCategory="Alle";this.render();},false,"back"+(selected?" active":""));
      b.setAttribute("aria-pressed",String(selected));row.append(b);
    }
    body.append(row);
  }
  locationMatches(record){
    return this.stockLocation==="Alle"||(this.stockLocation==="unknown"?!record.storage_location:record.storage_location===this.stockLocation);
  }
  setStockMode(mode){
    this.stopCellarTimer();this.autoCellar=false;
    this.popupMode=mode;this.manageView="stock";this.stockEditor=null;this.productEditor=null;this.libraryAdd=null;this.marketForm=null;
    this.stockQuery="";this.stockCategory="Alle";this.error="";this.render();
  }
  popupCategoryBar(body,groups) {
    const row=this.node("div",undefined,"category-row");
    const names=["Alle",...groups.map(([c])=>c)];
    if(!names.includes(this.stockCategory)) this.stockCategory="Alle";
    for(const name of names) {
      const [icon,color]=this.categoryMeta(name);
      const b=this.button("",()=>{this.stockCategory=name;this.render();},false,"category-tile"+(name===this.stockCategory?" current":""));
      b.style.setProperty("--cat",color);b.setAttribute("aria-pressed",String(name===this.stockCategory));
      b.setAttribute("aria-label",name);b.title=name;
      b.append(this.icon(icon),this.node("span",CATEGORY_LABELS[name]||name));row.append(b);
    }
    const toolbar=this.node("div",undefined,"category-toolbar");
    toolbar.append(row);
    if(this.popup==="stock"&&this.popupMode==="all"){
      const managing=this.popupMode==="manage";
      const toggle=this.button("",()=>{
        this.setStockMode(managing?"all":"manage");
      },false,"category-tile mode-toggle"+(managing?" current":""));
      const label=managing?"Pakken":"Beheren";
      toggle.style.setProperty("--cat","var(--primary-color,#5596c6)");
      toggle.setAttribute("aria-label",label);toggle.title=label;
      toggle.append(this.icon(managing?"basket-outline":"cog-outline"),this.node("span",label));
      toolbar.append(toggle);
    }
    body.append(toolbar);
  }
  editLibraryProduct(id,record={}) {
    this.marketMessage="";
    this.deleteConfirm=null;
    const key=id||"product-"+Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,"0")).join("");
    this.productEditor={product_id:key,name:record.name||"",category:record.category||"",stock_name:record.stock_name||"",
      stock_quantity_per_package:record.stock_quantity_per_package??"",unit:record.unit||"",package_unit:record.package_unit||"",
      package_size:record.package_size??"",package_price:record.package_price??"",comparison_unit:record.comparison_unit||"",
      comparison_size:record.comparison_size??"",comparison_group:record.comparison_group||"",brand:record.brand||"",
      product_text:record.product_text||"",product_url:record.product_url||"",image_url:record.image_url||"",ean:record.ean||"",
      receipt_aliases:(record.receipt_aliases||[]).join("\n"),receipt_size_text:record.receipt_size_text||"",
      receipt_reference_price:record.receipt_reference_price??""};
    this.error="";this.render();
  }
  libraryField(parent,editor,key,label,opts={}) {
    const wrap=this.node("label",undefined,"stock-edit-field"+(opts.wide?" wide":""));
    wrap.append(this.node("span",label,"stock-edit-label"));
    const input=this.node(opts.choices?"select":opts.multiline?"textarea":"input");
    input.setAttribute("aria-label",label);input.disabled=this.busy;
    if(opts.choices){
      const values=[...opts.choices];
      if(!values.includes(editor[key]))values.push(editor[key]);
      for(const value of values){const option=this.node("option",value||opts.emptyLabel||"Onbekend");option.value=value;input.append(option);}
      input.value=editor[key];
      input.onchange=ev=>{editor[key]=ev.currentTarget.value;if(key==="stock_name")editor.stock_quantity_per_package="";this.render();};
    } else {
      if(opts.multiline)input.rows=3;else input.type=opts.type||"text";
      if(opts.type==="number"){input.min="0";input.step=opts.step||"0.001";input.inputMode="decimal";}
      else input.maxLength=opts.maxLength||200;
      input.value=editor[key]??"";input.placeholder=opts.placeholder||"Optioneel";
      input.oninput=ev=>{editor[key]=ev.currentTarget.value;};
    }
    wrap.append(input);if(opts.help)wrap.append(this.node("span",opts.help,"small"));parent.append(wrap);
  }
  async saveLibraryProduct() {
    const e=this.productEditor;if(!e||this.busy)return;
    const payload={product_id:e.product_id,name:e.name.trim(),stock_name:e.stock_name||null,
      receipt_aliases:e.receipt_aliases.split("\n").map(v=>v.trim()).filter(Boolean)};
    for(const k of ["category","unit","package_unit","comparison_unit","comparison_group","brand","product_text","product_url","image_url","ean","receipt_size_text"])payload[k]=e[k].trim()||null;
    for(const k of ["stock_quantity_per_package","package_size","package_price","comparison_size","receipt_reference_price"]) {
      payload[k]=String(e[k]).trim()===""?null:Number(e[k]);
      if(payload[k]!==null&&!Number.isFinite(payload[k])){this.error="Controleer de getallen";this.render();return;}
    }
    if(!payload.name){this.error="Vul een productnaam in";this.render();return;}
    const ok=await this.call("upsert_product",payload);
    if(ok){this.productEditor=null;this.render();}
  }
  async saveLibraryLink(){
    const e=this.libraryAdd;if(!e||this.busy)return;
    const name=e.stock_name.trim();if(!name){this.error="Vul een voorraadartikel in";this.render();return;}
    const payload={product_id:e.product_id,stock_name:name,unit:e.unit};
    if(String(e.stock_quantity_per_package).trim()!=="")payload.stock_quantity_per_package=Number(e.stock_quantity_per_package);
    const ok=await this.call("add_product_to_stock",payload);
    if(ok){this.libraryAdd=null;this.render();}
  }
  openMarket(productId=null) {
    this.marketMessage="";
    this.marketForm={productId,url:"",category:"",price:false,preview:null};
    this.error="";
    this.render();
  }
  async submitMarket() {
    const f=this.marketForm;
    if(!f||this.busy)return;
    const service=f.preview?(f.productId?"refresh_product":"import_product"):"lookup_product";
    const payload=f.productId?{product_id:f.productId}:{};
    if(f.preview){
      payload.preview_id=f.preview.preview_id;
      payload.include_price=f.price;
      if(f.category&&!f.productId)payload.category_id=f.category;
    }else if(f.url.trim())payload.product_url=f.url.trim();
    this.busy=true;this.error="";this.render();
    try{
      const answer=await this._hass.callWS({type:"call_service",domain:"eetplanning",service,service_data:{payload},return_response:true});
      const result=answer.response||answer;
      if(this.marketForm!==f)return;
      if(service==="lookup_product"){
        if(!result.product)throw Error("Geen product gevonden.");
        f.preview=result;
      }else{
        this.stockQuery=this._state?.attributes?.products?.[result.product_id]?.name||f.preview.product.name;
        this.marketMessage=(f.productId?"Aangevuld: ":"Geïmporteerd: ")+this.stockQuery;
        this.marketForm=null;
      }
    }catch(err){
      this.error=err.message||String(err);
    }finally{this.busy=false;this.render();}
  }
  renderMarket(body,a) {
    const f=this.marketForm,existing=a.products?.[f.productId],r=f.preview;
    const box=this.node("div",undefined,"popup-results central-settings market-preview");
    const names=Object.values(a.supermarkets||{}).filter(x=>x.enabled).map(x=>x.name);
    body.append(box);
    box.append(this.node("strong",f.productId?"Product aanvullen":"Importeren via productlink"));
    if(existing)box.append(this.node("div","Bibliotheek · "+existing.name,"small"));
    if(this.error)box.append(this.node("div",this.error,"warn"));
    if(!r){
      if(existing?.product_url)box.append(this.node("div",existing.product_url,"small"));
      else this.libraryField(box,f,"url","Productlink",{maxLength:2048,placeholder:"https://…",wide:true});
      box.append(this.node("div","Beschikbaar: "+names.join(", ")+". Alleen de openbare productpagina wordt opgehaald. Je controleert het voorstel vóór het opslaan.","small"));
      return;
    }
    const p=r.product,c=r.changes,summary=this.node("section"),line=this.node("div",undefined,"settings-line");
    if(p.image_url){
      const img=this.node("img");img.alt="";img.onerror=()=>{img.hidden=true;};img.width=64;img.height=64;img.referrerPolicy="no-referrer";
      img.src=p.image_url;line.append(img);
    }
    const title=this.node("div",undefined,"spacer");
    title.append(this.node("strong",p.name),this.node("div",[p.brand,"Art. "+r.sku,p.ean?"EAN "+p.ean:null].filter(Boolean).join(" · "),"small"));
    line.append(title);summary.append(line);box.append(summary);
    if(r.matches.length){
      box.append(this.node("div","Mogelijk al aanwezig. Controleer de link en EAN van deze producten:","warn"));
      for(const match of r.matches)box.append(this.button(match.name,()=>{
        this.marketForm=null;this.stockQuery=match.name;this.error="";this.render();
      },false,"back"));
      return;
    }
    const fields=[["name","Naam"],["brand","Merk"],["ean","EAN"],["image_url","Foto"],["product_url","Link"]]
      .filter(([key])=>c[key]).map(([,label])=>label);
    if(c.package_size)fields.push("Verpakking · "+c.package_size+" "+c.unit);
    if(fields.length)summary.append(this.node("div","Overnemen: "+fields.join(", "),"small"));
    if(!r.preview_id)box.append(this.node("div","Er ontbreken geen gegevens die we kunnen aanvullen.","small"));
    if(!existing&&r.preview_id){
      const select=this.node("select");select.setAttribute("aria-label","Categorie");select.disabled=this.busy;
      for(const id of ["",...(a.category_order||[])]){
        const option=this.node("option",a.categories?.[id]?.name||"Geen categorie");option.value=id;select.append(option);
      }
      select.value=f.category;select.onchange=e=>{f.category=e.currentTarget.value;};box.append(select);
    }
    if(p.package_price!=null){
      const price=p.package_price.toLocaleString("nl-NL",{style:"currency",currency:"EUR"});
      if(c.package_price!=null){
        const label=this.node("label",undefined,"settings-line stock-lock"),input=this.node("input");
        input.type="checkbox";input.checked=f.price;input.disabled=this.busy;
        input.onchange=e=>{f.price=e.currentTarget.checked;this.render();};
        label.append(input,this.node("span",price+" als richtprijs opslaan","spacer"));box.append(label);
      }else summary.append(this.node("div","Online "+price+" · eigen prijs blijft behouden","small"));
    }
    box.append(this.node("div","Controleer het artikel en de verpakking. Onlineprijzen kunnen per filiaal afwijken. Voorraad en bonprijzen blijven gelijk.","small"));
  }
  marketFooter(footer) {
    const f=this.marketForm,r=f.preview,row=this.node("div",undefined,"undo-footer");
    row.append(this.button("← Terug",()=>{
      if(r){f.preview=null;f.price=false;}else this.marketForm=null;
      this.error="";this.render();
    },false,"back"));
    const canApply=r?.preview_id&&!r.matches.length&&Object.keys(r.changes).some(key=>key!=="package_price"||f.price);
    const action=r?(f.productId?"Aanvullen":"Importeren"):"Gegevens ophalen";
    row.append(this.button(this.busy?"Even geduld…":action,()=>this.submitMarket(),Boolean(r&&!canApply),"primary"));
    footer.append(row);
  }
  renderProductLibrary(body,a){
    if(this.marketForm){this.renderMarket(body,a);return;}
    const enabled=Object.values(a.supermarkets||{}).some(p=>p.enabled);
    const products=a.products||{},stock=a.stock||{};
    const results=this.node("div",undefined,"popup-results");
    if(this.productEditor){
      const e=this.productEditor,grid=this.node("div",undefined,"stock-edit-grid");
      results.append(this.node("div","Specifiek product","title"),grid);
      const field=(k,l,o)=>this.libraryField(grid,e,k,l,o);
      const number={type:"number"};
      field("name","Productnaam",{wide:true});field("brand","Merk");field("category","Categorie",{choices:["",...homeCategoryNames(a)]});
      field("stock_name","Gekoppeld voorraadartikel",{choices:["",...Object.keys(stock).sort((a,b)=>a.localeCompare(b,"nl"))],emptyLabel:"Geen voorraadbeheer",wide:true});
      if(e.stock_name)field("stock_quantity_per_package","Voorraadhoeveelheid per aankoopverpakking ("+(stock[e.stock_name]?.unit||"eenheid")+")",{...number,wide:true,help:"Optioneel; alleen invullen als de omrekening bekend is."});
      field("unit","Producteenheid",{choices:["",...STOCK_UNITS]});
      field("package_unit","Aankoopverpakking",{choices:["",...PACK_UNITS]});
      field("package_size","Producteenheden per verpakking",number);
      field("package_price","Referentieprijs verpakking (€)",{...number,step:"0.01"});
      field("comparison_unit","Vergelijkingseenheid",{choices:["","stuk","kg","liter","l","rol","tablet"]});
      field("comparison_size","Vergelijkbare inhoud per producteenheid",number);
      field("comparison_group","Vergelijkingsgroep",{wide:true});
      field("product_text","Productomschrijving",{wide:true,multiline:true,maxLength:1000});
      field("product_url","Productlink",{wide:true,type:"url",maxLength:2048});
      field("image_url","Productfoto (HTTPS-afbeeldingslink)",{wide:true,type:"url",maxLength:2048,help:"Directe link naar de productfoto, bijvoorbeeld van Jumbo. Geen productpagina."});
      field("ean","EAN / GTIN",{maxLength:14});
      field("receipt_aliases","Kassabonbenamingen (één per regel)",{wide:true,multiline:true,maxLength:20000});
      field("receipt_size_text","Inhoud op kassabon / referentie",{wide:true,help:"Kan voorlopig of onbekend zijn."});
      field("receipt_reference_price","Prijs op kassabon (€)",{...number,step:"0.01",help:"Een referentie, geen reguliere prijs."});
      if(products[e.product_id])results.append(this.button("Product verwijderen",()=>this.requestDelete("product",e.product_id,products[e.product_id]),false,"danger full"));
    } else if(this.libraryAdd){
      const e=this.libraryAdd,grid=this.node("div",undefined,"stock-edit-grid");
      results.append(this.node("div","Aan voorraad koppelen","title"),this.node("div","Kies een bestaand voorraadartikel of maak een nieuw artikel. Er wordt geen voorraad bijgeteld.","small"),grid);
      this.libraryField(grid,e,"stock_name","Voorraadartikel",{wide:true,help:"Gebruik exact de naam van een bestaand artikel om het te koppelen."});
      const names=this.node("div",undefined,"row wide");
      const select=this.node("select");select.setAttribute("aria-label","Kies bestaand voorraadartikel");
      for(const v of ["",...Object.keys(stock).sort((a,b)=>a.localeCompare(b,"nl"))]){const opt=this.node("option",v||"Kies bestaand artikel…");opt.value=v;select.append(opt);}
      select.value=Object.hasOwn(stock,e.stock_name)?e.stock_name:"";
      select.onchange=ev=>{if(ev.currentTarget.value){e.stock_name=ev.currentTarget.value;e.unit=stock[e.stock_name].unit;e.stock_quantity_per_package="";this.render();}};names.append(select);grid.append(names);
      this.libraryField(grid,e,"unit","Eenheid nieuw voorraadartikel",{choices:STOCK_UNITS,wide:true});
      this.libraryField(grid,e,"stock_quantity_per_package","Voorraadhoeveelheid per aankoopverpakking",{type:"number",wide:true});
    } else {
      const search=this.node("input",undefined,"full");search.placeholder="Zoek product, merk of kassabon…";search.value=this.stockQuery;search.setAttribute("aria-label","Zoek bibliotheek");
      search.oninput=ev=>{this.marketMessage="";this.stockQuery=ev.currentTarget.value;this.render();};
      const query=this.stockQuery.toLocaleLowerCase("nl");
      if(this.marketMessage){
        const note=this.node("div",this.marketMessage,"small");note.setAttribute("role","status");results.append(note);
      }
      const list=this.node("div",undefined,"stock-manage-list");
      for(const [id,p] of Object.entries(products).sort(([,a],[,b])=>homeCategoryRank(this._state?.attributes||{},a.category||"Overig")-homeCategoryRank(this._state?.attributes||{},b.category||"Overig")||a.name.localeCompare(b.name,"nl"))){
        if(![p.name,p.brand,p.product_text,p.stock_name,...(p.receipt_aliases||[])].filter(Boolean).join(" ").toLocaleLowerCase("nl").includes(query))continue;
        const row=this.node("div",undefined,"library-row");row.dataset.key=id;
        const label=this.node("div",undefined,"spacer");label.append(this.node("div",p.name,"stock-manage-name"),
          this.node("div",p.stock_name?"Voorraad: "+p.stock_name:"Geen voorraadbeheer","small"));
        row.append(label);
        if(enabled){
          const lookup=this.button("",()=>this.openMarket(id),false,"step");
          lookup.title="Product aanvullen";lookup.setAttribute("aria-label","Aanvullen: "+p.name);
          lookup.append(this.icon("cloud-download-outline"));row.append(lookup);
        }
        row.append(this.button("Bewerken",()=>this.editLibraryProduct(id,p),false,"back"));
        if(!p.stock_name)row.append(this.button("+ Voorraad",()=>{this.libraryAdd={product_id:id,stock_name:p.name,unit:p.unit||"stuk",stock_quantity_per_package:""};this.error="";this.render();},false,"back"));
        list.append(row);
      }
      if(!list.children.length)list.append(this.node("div","Geen producten gevonden","small"));
      results.append(list);
      const actions=this.node("div",undefined,enabled?"undo-footer":"");
      actions.append(this.button("+ Nieuw product",()=>this.editLibraryProduct(null),false,"primary full"));
      if(enabled)actions.append(this.button("Via productlink",()=>this.openMarket(),false,"back"));
      body.append(search,results,actions);
      return;
    }
    body.append(results);
  }
  popupManageRow(name,record,category) {
    const q=record.quantity,step=record.step??1,pack=record.package_size??1;
    const fmt=n=>Number(n).toLocaleString("nl-NL",{maximumFractionDigits:3,useGrouping:false});
    const line=this.node("div",undefined,"stock-manage-row");
    line.dataset.key=name;
    line.style.setProperty("--cat",this.categoryMeta(category)[1]);
    const main=this.node("div",undefined,"stock-manage-main");
    const label=this.node("div",undefined,"stock-manage-label");
    const product=this.node("div",name,"stock-manage-name");product.title=name;
    const display=stockDisplay(record);
    const detail=this.node("div",[display.detail||record.unit,"min. "+fmt(record.minimum)+(record.minimum_locked?" (vast)":"")].join(" · "),"small");
    detail.title=detail.textContent;
    label.append(product,detail);
    const amount=this.node("div",undefined,"stock-manage-amount");
    amount.append(this.node("strong",display.value,"stock-manage-number"),this.node("span",display.unit,"small"));
    const controls=this.node("div",undefined,"stock-manage-controls");
    const minus=this.button("−",()=>this.call("adjust_stock",{name,steps:-1}),q==null||q<step,"step");
    const plus=this.button("+",()=>this.call("adjust_stock",{name,steps:1}),q==null||q+step>1000000,"step");
    const settings=this.button("",()=>this.editStock(name,record),false,"step");
    settings.append(this.icon("cog-outline"));
    minus.setAttribute("aria-label","Verlaag "+name+" met "+fmt(step));
    plus.setAttribute("aria-label","Verhoog "+name+" met "+fmt(step));
    settings.setAttribute("aria-label","Instellingen "+name);
    controls.append(minus,plus,settings);main.append(label,amount,controls);
    const extra=this.node("div",undefined,"stock-manage-extra");
    const price=record.target_quantity==null?"":"Doel "+fmt(record.target_quantity)+" "+record.unit;
    const status=q==null?"Nog tellen":q<=record.minimum?"Aanvullen":"";
    extra.append(this.node("span",[status,price].filter(Boolean).join(" · "),"small spacer"));
    if(pack!==step) {
      const addPack=this.button("+1 "+(record.package_unit||"verpakking"),()=>this.call("adjust_stock",{name,packages:1}),q==null||q+pack>1000000,"back");
      addPack.title="Voeg "+fmt(pack)+" "+record.unit+" toe";extra.append(addPack);
    }
    const listed=this.onList(name);
    const shopping=this.button(listed?"✓ Op lijst":"+ Boodschappen",()=>this.addShopping(name),q==null||q>record.minimum||listed||this.shoppingLoading||!this.shoppingItems,"back");
    shopping.style.visibility=q!=null&&q<=record.minimum?"visible":"hidden";
    extra.append(shopping);
    line.append(main,extra);return line;
  }
  popupStockTile(name,record,category,t,isMeal) {
    if(this.popupMode==="manage") return this.popupManageRow(name,record,category);
    const q=record.quantity;
    const step=record.step??1,pack=record.package_size??1;
    const fmt=n=>Number(n).toLocaleString("nl-NL",{maximumFractionDigits:3,useGrouping:false});
    if(this.popupMode==="all") {
      const tile=this.button("",()=>this.call("adjust_stock",{name,steps:-1}),q==null||q<step,"product-tile take-tile"+(q===0?" empty":""));
      tile.style.setProperty("--cat",this.categoryMeta(category)[1]);
      tile.dataset.key=name;
      tile.setAttribute("aria-label",name+": "+(q==null?"nog niet geteld":q+" "+record.unit+" op voorraad")+(q>=step?", pak "+fmt(step):""));
      const display=stockDisplay(record);
      tile.append(this.node("span",name,"product-name"),
        this.node("strong",display.value,"take-count"),
        this.node("span",display.unit,"small"));
      const details=this.node("div",undefined,"stock-take-detail");
      for(const line of display.details)details.append(this.node("span",line,"stock-take-line"));
      tile.append(details);
      return tile;
    }
    const tile=this.node("div",undefined,"product-tile manage-tile");
    tile.dataset.key=name;
    tile.style.setProperty("--cat",this.categoryMeta(category)[1]);
    tile.append(this.node("div",name,"product-name"),
      this.node("div",q==null?"Nog tellen":record.unit+" · stap "+fmt(step)+" · min. "+fmt(record.minimum)+(q===0?" · op":q<=record.minimum?" · aanvullen":""),"small"));
    const row=this.node("div",undefined,"tile-actions");
    const count=this.node("strong",q==null?"?":fmt(q),"count");
    if(isMeal) {
      row.append(count);
      if(record.recorded) row.append(this.node("span","✓","small"));
      else {
        const use=mode=>this.call("record_stock_use",{date:t.date,recipe_id:t.recipe_id,name,mode,...(mode==="use"?{amount:record.suggested_amount??step}:{})});
        row.append(this.button("−"+fmt(record.suggested_amount??step),()=>use("use"),q==null||q<(record.suggested_amount??step),"step"),this.button("Op",()=>use("empty")));
      }
    } else {
      const minus=this.button("−",()=>this.call("adjust_stock",{name,steps:-1}),q==null||q<step,"step");
      const plus=this.button("+",()=>this.call("adjust_stock",{name,steps:1}),q==null||q+step>1000000,"step");
      const settings=this.button("",()=>this.editStock(name,record),false,"step");
      settings.append(this.icon("cog-outline"));settings.setAttribute("aria-label","Instellingen "+name);
      minus.setAttribute("aria-label","Verlaag "+name+" met "+fmt(step));plus.setAttribute("aria-label","Verhoog "+name+" met "+fmt(step));
      row.classList.add("three-controls");tile.append(count);row.append(minus,plus,settings);
    }
    tile.append(row);
    const actions=this.node("div",undefined,"tile-links");
    if(!isMeal&&pack!==step) actions.append(this.button("+"+fmt(pack)+" ("+(record.package_unit||"verpakking")+")",()=>this.call("adjust_stock",{name,packages:1}),q==null||q+pack>1000000,"back"));
    if(!isMeal&&record.unit_price!=null) actions.append(this.node("span","€ "+fmt(record.unit_price)+"/"+record.comparison_unit,"small"));
    if(isMeal&&record.recorded) actions.append(this.node("span","✓ Bijgewerkt","small"));
    if(q!=null&&q<=record.minimum) {
      const listed=this.onList(name);
      actions.append(this.button(listed?"✓ Op lijst":"+ Boodschappen",()=>this.addShopping(name),listed||this.shoppingLoading||!this.shoppingItems,"back"));
    }
    tile.append(actions);return tile;
  }
  // Update existing controls in place, rather than replacing the dialog on each HA state change.
  syncPopupNode(oldNode,newNode) {
    if(oldNode.nodeType!==newNode.nodeType||oldNode.nodeName!==newNode.nodeName||
       (oldNode.nodeType===1&&oldNode.dataset.key!==newNode.dataset.key)) {
      oldNode.replaceWith(newNode);return;
    }
    if(oldNode.nodeType===3) {
      if(oldNode.data!==newNode.data) oldNode.data=newNode.data;
      return;
    }
    if(oldNode.nodeType!==1) return;
    for(const attr of [...oldNode.attributes]) if(!newNode.hasAttribute(attr.name)) oldNode.removeAttribute(attr.name);
    for(const attr of [...newNode.attributes]) if(oldNode.getAttribute(attr.name)!==attr.value) oldNode.setAttribute(attr.name,attr.value);
    for(const event of ["onclick","oninput","onkeydown","onchange"]) oldNode[event]=newNode[event];
    if(["INPUT","TEXTAREA"].includes(oldNode.tagName)&&oldNode.value!==newNode.value) oldNode.value=newNode.value;
    if(oldNode.tagName==="INPUT"&&oldNode.type==="checkbox")oldNode.checked=newNode.checked;
    const before=[...oldNode.childNodes],after=[...newNode.childNodes];
    for(let i=0;i<after.length;i++){
      if(before[i]) this.syncPopupNode(before[i],after[i]);
      else oldNode.append(after[i]);
    }
    for(let i=after.length;i<before.length;i++) before[i].remove();
    if(oldNode.tagName==="SELECT"&&oldNode.value!==newNode.value) oldNode.value=newNode.value;
  }
  renderFreezerPopup(body,a) {
    const current=new Map((a.freezer||[]).map(x=>[x.batch_id,x]));
    // Keep an emptied batch in the same slot until the popup is closed.
    for(const [id,batch] of current) this.freezerSession.set(id,batch);
    const total=[...current.values()].reduce((sum,x)=>sum+x.portions,0);
    body.append(this.node("div",total+" portie(s) · tik op een gerecht om één portie te pakken","small"));
    const results=this.node("div",undefined,"popup-results");
    const grid=this.node("div",undefined,"product-grid freezer-grid");
    const expiring=new Set((a.expiring||[]).map(x=>x.batch_id));
    for(const [id,batch] of this.freezerSession) {
      const live=current.get(id);const q=live?.portions||0,available=live?.available_portions??q;
      const tile=this.button("",()=>this.call("consume_freezer",{batch_id:id,portions:1}),available===0,"product-tile freezer-tile"+(q===0?" empty":""));
      tile.dataset.key=id;
      tile.style.setProperty("--cat",this.categoryMeta("Diepvries")[1]);
      tile.setAttribute("aria-label",batch.name+", "+q+" porties"+(batch.note?", "+batch.note:""));if(batch.note)tile.title=batch.note;
      tile.append(this.node("span",batch.name,"product-name"),this.node("strong",String(q),"take-count"),
        this.node("span","Ingevroren "+batch.frozen_on,"small"),
        this.node("span","Richtdatum "+batch.quality_date,"small"),
        this.node("span",q===0?"Op":available===0?"Alles gereserveerd":available<q?available+" vrij · "+(q-available)+" gereserveerd":expiring.has(id)?"Binnenkort gebruiken":"Tik om te pakken",expiring.has(id)&&q>0?"small warn":"small"));
      if(batch.note){const note=this.node("span",batch.note,"freezer-note");tile.insertBefore(note,tile.children[2]);tile.classList.add("has-note");}
      grid.append(tile);
    }
    if(!this.freezerSession.size) results.append(this.node("div","Geen porties op voorraad","small"));
    results.append(grid);body.append(results);
  }
  renderPopup(dialog,a) {
    const oldBody=dialog.querySelector(".popup-body");
    const scroll=oldBody?.scrollTop||0;
    const oldResults=dialog.querySelector(".popup-results");
    const resultsScroll=oldResults?.scrollTop||0;
    const library=this.popup==="stock"&&this.popupMode==="manage"&&this.manageView==="products";
    const viewKey=[this.popup,this.popupMode,this.manageView,this.stockCategory,this.stockLocation,this.stockEditor?.name||"",this.productEditor?.product_id||"",this.libraryAdd?.product_id||"",this.marketForm?(this.marketForm.preview?"preview":"lookup"):"",this.deleteConfirm?.id||"",this.popup==="recipe"?this.recipeId||"catalog":"",this.recipeEditor?"recipe-edit":""].join("|");
    const sameView=dialog.dataset.viewKey===viewKey;
    dialog.dataset.viewKey=viewKey;
    const oldCategories=dialog.querySelector(".category-row");
    const categoryScroll=oldCategories?.scrollLeft||0;
    const active=this.shadowRoot.activeElement;
    const focused=active&&dialog.contains(active)?active.getAttribute("aria-label"):null;
    const selection=focused&&active.tagName==="INPUT"&&active.type!=="number"?[active.selectionStart,active.selectionEnd]:null;
    const header=this.node("div",undefined,"popup-header");
    const title=this.popup==="settings"?"Algemene instellingen":this.popup==="registration"?"Maaltijd registreren":this.popup==="recipe"?(this.recipeId?"Gerecht":"Gerechten"):this.deleteConfirm?"Verwijderen bevestigen":this.popup==="shopping"?"Boodschappen toevoegen":this.popup==="freezer"?"Vriezer":this.popupMode==="manage"?"Beheren":"Voorraad";
    const close=this.button("×",()=>this.closePopup(),false,"step");
    close.setAttribute("aria-label","Popup sluiten");
    header.append(this.node("div",title,"title spacer"),this.node("span","v"+EETPLANNING_CARD_VERSION,"card-version"),close);
    const body=this.node("div",undefined,"popup-body");
    const status=this.node("div",this.marketForm?"":this.error||(this.popup!=="freezer"&&this.shoppingError?"Boodschappen: "+this.shoppingError:""),"popup-status warn");
    status.setAttribute("role","status");
    body.append(status);
    if(this.popup==="stock"&&this.popupMode==="manage"&&!this.stockEditor&&!this.productEditor&&!this.libraryAdd&&!this.marketForm){
      const nav=this.node("div",undefined,"manage-nav");
      for(const [key,label] of [["stock","Voorraadartikelen"],["products","Productbibliotheek"]]){
        const selected=key===(library?"products":"stock");
        const b=this.button(label,()=>{this.manageView=key;this.marketMessage="";this.stockQuery="";this.stockCategory="Alle";this.error="";this.render();},false,"back"+(selected?" active":""));
        b.setAttribute("aria-pressed",String(selected));nav.append(b);
      }
      const take=this.button("",()=>this.setStockMode("all"),false,"back manage-take");
      take.append(this.icon("basket-outline"));take.title="Pakken";take.setAttribute("aria-label","Pakken");nav.append(take);
      body.append(nav);
    }
    if(this.popup==="settings"){
      renderCentralSettings(this,body,a);
    } else if(this.popup==="registration"){
      this.renderMealRegistration(body,a);
    } else if(this.popup==="recipe"){
      this.renderRecipePopup(body,a);
    } else if(this.deleteConfirm){
      this.renderDeleteConfirm(body);
    } else if(library) {
      this.renderProductLibrary(body,a);
    } else if(this.popup==="freezer") {
      this.renderFreezerPopup(body,a);
    } else if(this.popup==="stock"&&this.stockEditor) {
      const editor=this.node("div",undefined,"popup-results");
      this.renderStockEditor(editor);
      body.append(editor);
    } else {
      const t=a.today||{};
      const mealItems=!t.done?(t.stock_items||[]):[];
      let groups,isMeal=false;
      if(this.popup==="stock") {
        if(this.popupMode==="meal"&&!mealItems.length) this.popupMode="all";
        isMeal=this.popupMode==="meal";
        if(isMeal) body.append(this.node("div",(t.name||"Vandaag")+" · één keer afboeken of op melden","small"));
        groups=this.stockGroups(isMeal?Object.fromEntries(mealItems.map(x=>[x.name,x])):a.stock);
        if(this.popupMode==="all") groups=groups.map(([category,items])=>[category,items.filter(([,record])=>record.quantity!==0)]).filter(([,items])=>items.length);
        if(!isMeal){this.locationBar(body);groups=groups.map(([category,items])=>[category,items.filter(([,record])=>this.locationMatches(record))]).filter(([,items])=>items.length);}
      } else {
        const favorites=new Set(a.shopping_favorites||[]);
        groups=this.stockGroups(a.stock).map(([category,items])=>[category,items.filter(([name])=>favorites.has(name))]).filter(([,items])=>items.length);
        const known=new Set(groups.flatMap(([,items])=>items.map(([name])=>name)));
        const other=[...favorites].filter(name=>!known.has(name));
        if(other.length) groups.push(["Overige favorieten",other.map(name=>[name,{}])]);
        body.append(this.node("div","Tik op een product om het op de gezamenlijke lijst te zetten.","small"));
      }
      this.popupCategoryBar(body,groups);
      const search=this.node("input",undefined,"full");search.placeholder="Zoek product…";search.value=this.stockQuery;
      search.setAttribute("aria-label","Zoek product");
      const results=this.node("div",undefined,"popup-results");body.append(search,results);
      const update=()=>{
        const position=results.scrollTop;
        results.replaceChildren();let found=false;
        const managing=this.popup==="stock"&&this.popupMode==="manage";
        const grid=this.node("div",undefined,managing?"stock-manage-list":"product-grid"+(this.popup==="stock"&&this.popupMode!=="all"?" manage-grid":""));
        for(const [category,items] of groups) {
          if(this.stockCategory!=="Alle"&&this.stockCategory!==category) continue;
          const matches=items.filter(([name])=>name.toLocaleLowerCase("nl").includes(this.stockQuery.toLocaleLowerCase("nl")));
          if(!matches.length) continue;
          found=true;

          for(const [name,record] of matches) {
            if(this.popup==="stock") grid.append(this.popupStockTile(name,record,category,t,isMeal));
            else {
              const listed=this.onList(name);
              const b=this.button("",()=>this.addShopping(name),listed||this.shoppingLoading||!this.shoppingItems,"product-tile shopping-tile");
              b.dataset.key=name;
              b.style.setProperty("--cat",this.categoryMeta(category)[1]);
              b.append(this.icon(listed?"check-circle":"plus-circle-outline"),this.node("span",name,"product-name"));
              b.append(this.node("span",listed?"Op lijst":"Toevoegen","small shopping-status"));
              grid.append(b);
            }
          }
        }
        if(found) results.append(grid);
        else results.append(this.node("div",this.popup==="stock"&&this.popupMode==="all"&&!groups.length?"Geen voorraadproducten beschikbaar":"Geen producten gevonden","small"));
        results.scrollTop=position;
      };
      search.oninput=e=>{this.stockQuery=e.currentTarget.value;const live=e.currentTarget.closest(".popup-body")?.querySelector(".popup-results");if(live)live.scrollTop=0;this.render();};update();
      if(this.popup==="shopping"||this.popupMode==="manage") {
        const addRow=this.node("div",undefined,"row");
        const input=this.node("input",undefined,"spacer");
        input.placeholder=this.popup==="stock"?"Nieuw voorraadproduct…":"Ander product…";
        input.maxLength=100;input.value=this.popupName;input.setAttribute("aria-label","Nieuw product");
        input.oninput=e=>{this.popupName=e.currentTarget.value;};
        const add=()=>{
          const name=this.popupName.trim();if(!name)return;
          if(this.popup==="shopping"){
            if(!this.onList(name)&&this.shoppingItems) {this.popupName="";this.addShopping(name);}
          } else {
            if(Object.keys(a.stock||{}).some(x=>x.toLocaleLowerCase("nl")===name.toLocaleLowerCase("nl"))){
              this.error="Dit product bestaat al";this.render();return;
            }
            this.popupName="";this.editStock(name,{quantity:null,unit:"verpakking",minimum:1,category:this.stockCategory==="Alle"?"Overig":this.stockCategory,storage_location:storageLocations(this._state?.attributes).includes(this.stockLocation)?this.stockLocation:null});
          }
        };
        input.onkeydown=e=>{if(e.key==="Enter")add();};
        addRow.append(input,this.button("+",add,this.popup==="shopping"&&(this.shoppingLoading||!this.shoppingItems),"step"));
        body.append(addRow);
      }
    }
    const footer=this.node("div",undefined,"popup-footer");
    const stack=this.undoStacks[this.popup];
    if(this.popup==="registration"){
      const row=this.node("div",undefined,"undo-footer");
      if(this.registrationValid(a.today)){row.append(this.button("Annuleren",()=>this.closePopup(),this.busy,"back"),this.button("Opslaan",()=>this.saveMeal(a.today),this.busy,"primary"));}
      else row.append(this.button("Gereed",()=>this.closePopup(),this.busy,"primary"));
      footer.append(row);
    } else if(this.popup==="recipe"&&this.recipeEditor){
      const row=this.node("div",undefined,"undo-footer");row.append(this.button("Annuleren",()=>{this.recipeEditor=null;this.error="";this.render();},false,"back"),this.button("Opslaan",()=>this.saveRecipeEdit(),false,"primary"));footer.append(row);
    } else if(this.popup==="recipe"&&this.recipeId&&this.recipeFromCatalog){
      const row=this.node("div",undefined,"undo-footer");row.append(this.button("← Gerechten",()=>{this.recipeId=null;this.recipeRequest++;this.recipeLoading=false;this.render();},false,"back"),this.button("Gereed",()=>this.closePopup(),false,"primary"));footer.append(row);
    } else if(this.deleteConfirm){
      const row=this.node("div",undefined,"undo-footer");
      row.append(this.button("Annuleren",()=>{this.deleteConfirm=null;this.error="";this.render();}),this.button("Definitief verwijderen",()=>this.confirmDelete(),false,"danger"));footer.append(row);
    } else if(library&&this.marketForm){
      this.marketFooter(footer);
    } else if(library&&(this.productEditor||this.libraryAdd)){
      const row=this.node("div",undefined,"undo-footer");
      row.append(this.button("Annuleren",()=>{this.productEditor=null;this.libraryAdd=null;this.error="";this.render();}),this.button("Opslaan",()=>this.libraryAdd?this.saveLibraryLink():this.saveLibraryProduct(),false,"primary"));footer.append(row);
    } else if(this.popup==="stock"&&this.stockEditor){
      const row=this.node("div",undefined,"undo-footer");
      row.append(this.button("Annuleren",()=>{this.stockEditor=null;this.error="";this.render();}),
        this.button("Opslaan",()=>this.saveStockEditor(),false,"primary"));
      footer.append(row);
    } else if(stack) {
      const row=this.node("div",undefined,"undo-footer");
      const action=stack[stack.length-1];
      const undo=this.button("↶ Ongedaan maken",()=>this.undoLast(),!action);
      undo.setAttribute("aria-label",action?"Ongedaan maken: "+action.label:"Geen voorraadactie om ongedaan te maken");
      row.append(undo,this.button("Gereed",()=>this.closePopup(),false,"primary"));
      footer.append(row);
    } else footer.append(this.button("Gereed",()=>this.closePopup(),false,"primary full"));
    const nextNodes=[header,body,footer];
    if(sameView&&dialog.children.length===3) {
      const previous=[...dialog.children];
      nextNodes.forEach((node,i)=>this.syncPopupNode(previous[i],node));
    } else dialog.replaceChildren(...nextNodes);
    const liveBody=dialog.querySelector(".popup-body");
    if(liveBody) liveBody.scrollTop=sameView?scroll:0;
    const newResults=dialog.querySelector(".popup-results");
    if(newResults) newResults.scrollTop=sameView?resultsScroll:0;
    const newCategories=dialog.querySelector(".category-row");
    if(newCategories) newCategories.scrollLeft=categoryScroll;
    if(focused) {
      const next=[...dialog.querySelectorAll("[aria-label]")].find(x=>x.getAttribute("aria-label")===focused&&!x.disabled);
      if(next){next.focus({preventScroll:true});if(selection&&selection[0]!=null&&next.setSelectionRange)next.setSelectionRange(...selection);}
    }
  }
  commitRender(css,card,a) {
    const existing=this.shadowRoot.querySelector(".eet-popup");
    if(!this.popup||!a?.today) {
      if(existing?.open) existing.close();
      this.shadowRoot.replaceChildren(css,card);return;
    }
    let dialog=existing;
    if(dialog){
      const style=this.shadowRoot.querySelector("style");
      if(style&&style.textContent!==css.textContent) style.textContent=css.textContent;
      this.shadowRoot.querySelector("ha-card")?.replaceWith(card);
    } else {
      dialog=this.node("dialog",undefined,"eet-popup");
      dialog.setAttribute("aria-label",this.popup==="registration"?"Maaltijd registreren":this.popup==="recipe"?"Gerechten":this.popup==="shopping"?"Boodschappen toevoegen":this.popup==="freezer"?"Vriezer":"Voorraad");
      dialog.addEventListener("cancel",e=>{e.preventDefault();this.closePopup();});
      for(const event of ["pointerdown","keydown","input","scroll"])dialog.addEventListener(event,()=>this.touchCellar(),true);
      this.shadowRoot.replaceChildren(css,card,dialog);
    }
    // Lock both dimensions in pixels for this opening, independent of content and browser chrome.
    if(!dialog.dataset.lockedHeight) {
      const height=Math.max(160,Math.min(720,window.innerHeight-24));
      const width=Math.max(160,Math.min(720,window.innerWidth-24));
      for(const [key,value] of [["height",height],["min-height",height],["max-height",height],["width",width],["min-width",width],["max-width",width]]) dialog.style.setProperty(key,value+"px","important");
      dialog.dataset.lockedHeight=String(height);
    }
    this.renderPopup(dialog,a);
    if(!dialog.open) {
      const show=()=>{
        if(!dialog.isConnected||!this.popup||dialog.open)return;
        if(typeof dialog.showModal==="function") dialog.showModal();
        else dialog.setAttribute("open","");
      };
      if(dialog.isConnected) show();else requestAnimationFrame(show);
    }
  }
  renderShopping(card,a) {
    const header=this.node("div",undefined,"row");
    const count=(this.shoppingItems||[]).filter(x=>x.status!=="completed").length;
    header.append(this.node("div","Boodschappen","title"),this.node("span",undefined,"spacer"),
      this.button("↻",()=>this.loadShopping(),this.shoppingLoading,"step"));
    header.lastChild.setAttribute("aria-label","Boodschappen vernieuwen");
    card.append(header);
    if(this.shoppingError) card.append(this.node("div",this.shoppingError,"warn"));
    if(a.replenishment_error)card.append(this.node("div","Automatische aanvulling: "+a.replenishment_error,"warn"));
    if(this.shoppingLoading && this.shoppingItems===null) {card.append(this.node("div","Laden…","small"));return;}
    if(!this.shoppingItems) return;
    card.append(this.node("div",count+" nog te halen","small"));
    card.append(this.button("+ Boodschappen toevoegen",()=>this.openPopup("shopping"),false,"primary full"));
    card.append(this.button("Voorraad beheren",()=>this.openPopup("stock","manage"),false,"full"));
    const toolbar=this.node("div",undefined,"shopping-list-toolbar");
    toolbar.append(shoppingModeControls(this,a,"dish"));
    const toggle=this.button("",()=>{this.shoppingShowNotes=!this.shoppingShowNotes;this.render();},false,"back shopping-notes-toggle");
    toggle.append(this.icon(this.shoppingShowNotes?"text-box-outline":"text-box-off-outline"),this.node("span",this.shoppingShowNotes?"Details verbergen":"Details tonen"));
    toggle.setAttribute("aria-pressed",String(Boolean(this.shoppingShowNotes)));
    toolbar.append(toggle);card.append(toolbar);
    // Descriptions normally contain product notes, not group names. Only
    // explicitly marked groups and the built-in favorites label are headings.
    const groups=new Map();
    for(const item of this.shoppingItems){
      const owned=a.automatic_shopping?.[item.uid];
      const auto=Boolean(owned&&owned.summary===item.summary&&owned.description===(item.description||"")&&item.status==="needs_action"&&!item.due&&!item.due_date&&!item.due_datetime);
      const raw=(item.description||"").trim().split(/\r?\n/).filter(line=>!/^Eetplanning-ID: [a-f0-9]{32}$/.test(line)).join("\n");
      const lines=raw.split(/\r?\n/);
      const explicit=lines[0]?.match(/^Groep:\s*(.+)$/i);
      const group=explicit?explicit[1].trim():raw==="Vaste boodschappen"?raw:"";
      const note=explicit?lines.slice(1).join("\n").trim():group?"":raw;
      if(!groups.has(group))groups.set(group,[]);
      groups.get(group).push({item,note,auto});
    }
    const list=this.node("div",undefined,"shopping-list");
    const mode=this.shoppingMode||this.config.sort_mode||"dish";
    const byItem=new Map([...groups.values()].flat().map(x=>[x.item,x]));
    const display=shoppingDisplayGroups(this.shoppingItems,a,this.config,mode,this.shoppingProfileId).map(([name,items])=>[name,items.map(item=>byItem.get(item))]);
    for(const [group,items] of display){
      if(group){const title=this.node("div",group,"shopping-group");if(mode!=="dish"){const [symbol,color]=this.categoryMeta(group);title.style.borderLeft="3px solid "+color;title.style.paddingLeft="8px";title.prepend(this.icon(symbol));}list.append(title);}
      for(const {item,note,auto} of items){
        const done=item.status==="completed";
        const b=this.button("",()=>this.shoppingAction("update_item",{item:item.uid,status:done?"needs_action":"completed"}),!item.uid||this.shoppingLoading,"check-item shopping-check"+(done?" checked":""));
        b.setAttribute("role","checkbox");b.setAttribute("aria-checked",String(done));
        b.append(this.icon(done?"checkbox-marked":"checkbox-blank-outline"));
        const label=this.node("div",undefined,"shopping-label");
        label.append(this.node("span",item.summary||"","shopping-name"));
        if(note&&(auto||this.shoppingShowNotes))label.append(this.node("span",note,"shopping-note small"+(auto?" automatic-shopping-note":"")));
        b.append(label);
        if(note&&!auto&&!this.shoppingShowNotes)b.title=note;
        list.append(b);
      }
    }
    card.append(list);

  }
  render() {
    if(!this.shadowRoot||!this.config) return;
    const css=this.node("style");
    css.textContent=`
      :host{display:block;color:var(--primary-text-color)}
      ha-card{padding:12px;box-sizing:border-box;font-family:var(--paper-font-body1_-_font-family,inherit)}
      .row{display:flex;align-items:center;gap:8px;margin:6px 0}
      .spacer{flex:1;min-width:0}
      .title{font-size:var(--ha-font-size-l,18px);font-weight:600;line-height:1.3;overflow-wrap:anywhere}
      .small{font-size:12px;color:var(--secondary-text-color);line-height:1.5}
      .head{margin-bottom:8px}
      .head ha-icon{--mdc-icon-size:24px;color:var(--primary-text-color);background:var(--secondary-background-color);border-radius:50%;padding:8px}
      button,a.link{font:inherit;color:var(--primary-text-color);min-height:44px;box-sizing:border-box;cursor:pointer}
      button{border:0;border-radius:12px;background:var(--secondary-background-color);padding:6px 10px}
      button:disabled{opacity:.45;cursor:default}
      button:focus-visible,a:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
      .nav{display:flex;gap:4px;padding:3px;background:var(--secondary-background-color);border-radius:12px;margin-bottom:12px}
      .nav button{flex:1;min-width:0;padding:4px;font-size:12px;background:transparent;color:var(--secondary-text-color)}
      .nav button.step{flex:0 0 42px}.nav button.step ha-icon{--mdc-icon-size:20px}
      .central-settings{display:flex;flex-direction:column;gap:8px;min-width:0}.central-settings section{display:flex;flex-direction:column;gap:8px;border:1px solid var(--divider-color);border-radius:10px;padding:10px}
      .central-settings .settings-line{display:flex;align-items:center;gap:6px;min-width:0;flex-wrap:wrap}.central-settings .settings-line .spacer{flex:1;min-width:100px;overflow-wrap:anywhere}
      .central-settings input,.central-settings select{min-width:0;max-width:100%;width:100%}.central-settings input[type=color]{width:46px;padding:3px}.central-settings .category-setting{background:color-mix(in srgb,var(--cat) 12%,var(--card-background-color));border-left:3px solid var(--cat);border-radius:8px;padding:4px 6px}
      .central-settings .settings-line button{flex-shrink:0}.central-settings .small{overflow-wrap:anywhere}
      .nav button.active{background:var(--ha-card-background,var(--card-background-color));color:var(--primary-text-color);font-weight:600;box-shadow:0 1px 3px #00000012}
      .primary{background:color-mix(in srgb,var(--primary-color) 15%,var(--card-background-color));color:var(--primary-text-color);font-weight:600}
      .rating-compact-row{display:flex;align-items:center;justify-content:space-between;gap:6px;margin:6px 0;min-width:0}
      .rating-compact-label{flex:1;min-width:0;display:flex;flex-direction:column;font-size:13px;font-weight:600;line-height:1.25}
      .rating-compact-label .small{font-weight:400;line-height:1.2}
      .rating-compact-stars{display:flex;gap:2px;flex-shrink:0}
      .rating-star{padding:0;width:38px;min-height:44px;background:transparent;font-size:26px;line-height:1;color:var(--secondary-text-color);border-radius:8px}
      .rating-star.filled{color:var(--state-icon-active-color,#e4a126)}.rating-star.selected{background:color-mix(in srgb,var(--primary-color) 12%,var(--card-background-color))}
      @media(max-width:370px){.rating-star{width:30px;font-size:23px}.rating-compact-stars{gap:0}}
      .rating-options{display:flex;flex-direction:column;gap:4px;margin:6px 0}
      .rating-option{display:flex;align-items:center;text-align:left;gap:10px;width:100%;padding:6px 10px;background:var(--secondary-background-color)}
      .rating-option.selected{background:color-mix(in srgb,var(--primary-color) 12%,var(--card-background-color));box-shadow:inset 0 0 0 1px var(--primary-color)}
      .rating-stars{font-size:17px;white-space:nowrap;letter-spacing:1px;color:var(--secondary-text-color)}
      .rating-option.selected .rating-stars,.rating-summary .rating-stars{color:var(--state-icon-active-color,#e4a126)}
      .rating-label{font-size:13px;flex:1;min-width:0;overflow-wrap:anywhere}
      .rating-summary{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:4px 0}
      .full{width:100%;margin-top:8px}
      .line{padding:8px 0;border-bottom:1px solid var(--divider-color)}
      .week-meal-row{margin:0;gap:6px}.week-meal-row .spacer{min-width:0;overflow-wrap:anywhere}
      .week-hold{touch-action:pan-y;user-select:none;-webkit-touch-callout:none}
      .week-swap{flex-shrink:0;min-width:36px;width:36px}
      .week-confirm,.meal-alert{display:flex;flex-direction:column;gap:6px;margin:6px 0;padding:10px;border:1px solid var(--divider-color);border-radius:8px}
      .meal-basket{flex-shrink:0;display:flex;align-items:center;justify-content:center;gap:3px;min-width:40px;padding:5px;border:1px solid currentColor;border-radius:8px}
      .meal-basket.urgent,.meal-alert.urgent{--meal-warning:var(--error-color,#db4437)}
      .meal-basket.upcoming,.meal-alert.upcoming{--meal-warning:var(--warning-color,#e68a00)}
      .meal-basket{color:var(--meal-warning);background:color-mix(in srgb,var(--meal-warning) 12%,var(--card-background-color))}
      .meal-basket ha-icon{color:var(--meal-warning);--mdc-icon-size:24px}.meal-basket-count{font-size:12px;font-weight:600}
      .meal-alert{border-color:var(--meal-warning)}.meal-alert>strong{color:var(--meal-warning)}
      .meal-alert-line{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px}
      .line:last-child{border-bottom:0}
      .warn{color:var(--warning-color,#e4a126)}
      .back{background:transparent;color:var(--secondary-text-color);padding:0 6px}
      .step{min-width:44px;padding:0;font-size:20px}
      .count{min-width:24px;text-align:center;font-variant-numeric:tabular-nums}
      a.link{display:flex;align-items:center;gap:6px;text-decoration:none;color:var(--primary-color);font-size:13px}
      a.link ha-icon{--mdc-icon-size:17px}
      .ingredients{margin:4px 0;padding-inline-start:18px;font-size:13px}
      .shopping-group{font-size:12px;color:var(--secondary-text-color);font-weight:600;margin:12px 0 2px;white-space:pre-line}
      .automatic-shopping-note{color:var(--primary-color);font-weight:500}
      .shopping-list-toolbar{display:flex;justify-content:flex-end;margin:5px 0 2px}.shopping-notes-toggle{display:flex;align-items:center;gap:5px;font-size:12px;min-height:32px;padding:4px 8px}.shopping-notes-toggle ha-icon{--mdc-icon-size:16px}
      .shopping-list{display:flex;flex-direction:column;gap:0}.shopping-list .shopping-check{min-height:42px;padding:5px 2px;margin:0;align-items:center}.shopping-label{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}.shopping-name{line-height:1.35}.shopping-note{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.35}.shopping-list .shopping-group{margin:8px 0 2px}
      .check-item{display:flex;gap:8px;align-items:center;text-align:left;width:100%;background:transparent;border-radius:8px;padding:4px 2px;min-height:44px}
      .check-item ha-icon{flex:none;color:var(--primary-color);--mdc-icon-size:22px}
      .check-item span{overflow-wrap:anywhere}
      .check-item.checked span{text-decoration:line-through;color:var(--secondary-text-color)}
      .freezer-link{display:flex;align-items:center;gap:6px;justify-content:center;color:var(--secondary-text-color);background:transparent;font-size:13px;width:100%;margin-top:5px}
      .freezer-link ha-icon{--mdc-icon-size:18px}
      .nav .freezer-shortcut{flex:0 0 auto;min-width:44px;padding:4px 7px;display:flex;align-items:center;justify-content:center;gap:3px;color:var(--primary-color);border-inline-start:1px solid var(--divider-color);border-radius:8px;white-space:nowrap}
      .freezer-shortcut ha-icon{--mdc-icon-size:20px}.freezer-shortcut .freezer-count{font-size:11px;font-variant-numeric:tabular-nums;font-weight:600}.nav .freezer-shortcut.expiring{color:var(--warning-color,#e4a126)}
      .recipe-extra-row{flex-wrap:wrap}.recipe-extra-row .spacer{flex:1 1 120px}.recipe-extra-row input{width:64px;min-width:0}.recipe-extra-row .step{flex-shrink:0}.recipe-extra-section select{min-width:0}
      .recipe-freezer-toolbar{display:flex;gap:6px;flex-wrap:wrap;justify-content:space-between}.recipe-freezer-toolbar button{display:flex;gap:5px;align-items:center;font-size:12px}.recipe-freezer-toolbar button.active{background:var(--primary-color);color:var(--text-primary-color,#fff)}.recipe-freezer-tag{display:flex;align-items:center;gap:4px;color:var(--primary-color);font-size:12px}.recipe-freezer-tag.warn{color:var(--warning-color,#e4a126)}.recipe-freezer-tag ha-icon{--mdc-icon-size:16px}.stock-primary{background:var(--primary-color);color:var(--text-primary-color,#fff);justify-content:center;min-height:60px;font-size:16px;font-weight:600;margin:0 0 12px}.today-action.register-meal{background:color-mix(in srgb,var(--primary-color) 15%,var(--card-background-color));color:var(--primary-text-color);border-color:var(--primary-color)}
.today-action.register-meal.waiting{background:transparent;border-color:var(--divider-color);font-weight:500}
.today-action.register-meal.due{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:var(--primary-color)}
      .today-actions{display:flex;flex-direction:column;gap:8px;margin:10px 0}
      .today-action{display:flex;align-items:center;text-align:left;gap:10px;width:100%;padding:10px 12px;min-height:56px;border-radius:12px;border:1px solid transparent;box-sizing:border-box}
      .today-action ha-icon{flex-shrink:0;--mdc-icon-size:24px}.today-action .action-label{display:flex;flex:1;min-width:0;flex-direction:column;gap:2px;overflow-wrap:anywhere;line-height:1.35}.today-action .action-label strong{font-size:14px}.today-action .action-label .small{line-height:1.35}
      .today-action.thaw-pending{background:color-mix(in srgb,var(--primary-color) 12%,var(--card-background-color));border-color:var(--primary-color);color:var(--primary-text-color)}.today-action.thaw-pending ha-icon{color:var(--primary-color)}
      .today-action.thaw-done{min-height:44px;background:var(--secondary-background-color);padding:6px 10px}.today-action.thaw-done ha-icon{color:var(--success-color,#278846);--mdc-icon-size:20px}.today-action.thaw-done .action-label strong{font-size:13px}
      .today-action.register-meal{background:color-mix(in srgb,var(--primary-color) 15%,var(--card-background-color));color:var(--primary-text-color);border-color:var(--primary-color);justify-content:center;min-height:52px;font-weight:600;font-size:15px}
      .today-action.register-meal ha-icon{--mdc-icon-size:22px}
      .today-action .action-tail{--mdc-icon-size:18px;color:var(--secondary-text-color)}
      .chips{display:flex;flex-wrap:wrap;gap:4px;margin:6px 0}
      .chip{font-size:12px}
      .eet-popup{position:fixed;inset:50% auto auto 50%;transform:translate(-50%,-50%);margin:0;padding:0;border:1px solid var(--divider-color);border-radius:var(--ha-card-border-radius,16px);color:var(--primary-text-color);background:var(--ha-card-background,var(--card-background-color,#fff));width:min(720px,calc(100vw - 24px));max-width:calc(100vw - 24px);height:min(640px,calc(100vh - 24px));height:min(640px,calc(100dvh - 24px));max-height:calc(100vh - 24px);max-height:calc(100dvh - 24px);box-sizing:border-box;overflow:hidden}
      .eet-popup[open]{display:grid;grid-template-rows:auto minmax(0,1fr) auto;align-content:stretch}
      .popup-body{height:100%;box-sizing:border-box}
      .eet-popup::backdrop{background:rgba(0,0,0,.50)}
      .popup-header,.popup-footer{padding:6px 12px;flex-shrink:0}
      .popup-header{display:flex;align-items:center;gap:8px;border-bottom:1px solid var(--divider-color)}
      .popup-body{padding:6px 12px 8px;flex:1 1 0;display:flex;flex-direction:column;gap:4px;overflow:hidden;min-height:0;overscroll-behavior:contain}
      .popup-body > .nav{margin:0;padding:2px}
      .popup-body > .nav button{min-height:36px}
      .popup-body > input.full{margin:0;min-height:36px;height:36px}
      .popup-body > .row{margin:0}
      .popup-body > .row input{min-height:36px;height:36px}
      .popup-body > :not(.popup-results){flex-shrink:0}
      .popup-body > .small{min-height:18px;line-height:18px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
      .popup-status{height:0;line-height:16px;font-size:12px;overflow:auto;white-space:nowrap;scrollbar-width:none}
      .popup-status:not(:empty){height:16px}
      .popup-results{flex:1 1 0;min-height:0;overflow:auto;overflow-anchor:none;overscroll-behavior:contain;scrollbar-gutter:stable;padding:0 5px 6px 0}
      .popup-results,.category-row{scrollbar-width:thin;scrollbar-color:var(--divider-color) transparent}
      .popup-results::-webkit-scrollbar{width:5px;height:5px}
      .category-row::-webkit-scrollbar{height:4px;width:4px}
      .popup-results::-webkit-scrollbar-track,.category-row::-webkit-scrollbar-track{background:transparent}
      .popup-results::-webkit-scrollbar-thumb,.category-row::-webkit-scrollbar-thumb{background:var(--divider-color);border-radius:8px}
      .popup-results::-webkit-scrollbar-thumb:hover,.category-row::-webkit-scrollbar-thumb:hover{background:var(--secondary-text-color)}
      @supports selector(::-webkit-scrollbar){.popup-results,.category-row{scrollbar-width:auto;scrollbar-color:auto}}
      .popup-results > .shopping-group:first-child{margin-top:4px}
      @media(max-height:440px){.popup-body{overflow:auto;display:block}.popup-results{overflow:visible}.popup-body > .small{white-space:normal}}
      .popup-footer{border-top:1px solid var(--divider-color)}
      .popup-footer .full{margin-top:0}
      .undo-footer{display:grid;grid-template-columns:1fr 1fr;gap:8px}
      .undo-footer button{min-width:0;white-space:normal}
      .stock-edit-section{margin:10px 0;padding:10px;border:1px solid var(--divider-color);border-radius:10px}
      .stock-edit-heading{font-size:14px;font-weight:600;margin-bottom:2px}
      .stock-edit-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 10px;margin-top:8px}
      .stock-edit-field{display:flex;flex-direction:column;gap:3px;min-width:0}
      .stock-edit-field.wide{grid-column:1/-1}
      .stock-edit-label{font-size:12px;color:var(--secondary-text-color);font-weight:500;line-height:1.3}
      .stock-edit-field input,.stock-edit-field select,.stock-edit-field textarea{width:100%;min-width:0;min-height:40px;box-sizing:border-box}
      .stock-lock{align-items:center;font-size:12px}.stock-lock input{width:20px;height:20px;min-height:20px;flex-shrink:0}
      .stock-edit-grid .wide{grid-column:1/-1}
      .manage-nav{display:flex;align-items:center;gap:6px;flex-shrink:0;padding:2px 0 6px}
      .manage-nav button{flex:1;min-width:0;font-size:12px;padding:8px 4px;white-space:normal}
      .manage-nav button.active{background:var(--primary-color);color:var(--text-primary-color,#fff)}
      .manage-nav .manage-take{flex:0 0 40px;min-width:40px}
      .meal-stock-section{display:flex;flex-direction:column;gap:8px;margin:8px 0;padding:8px;border:1px solid var(--divider-color);border-radius:8px}
      .meal-stock-line{display:flex;align-items:center;gap:6px;border-bottom:1px solid var(--divider-color);padding:6px 0;min-width:0}
      .meal-stock-line .spacer{min-width:0;overflow-wrap:anywhere}.meal-stock-line input[type=number]{width:72px;min-width:48px;box-sizing:border-box}.meal-stock-line input[type=checkbox]{width:18px;height:18px;flex-shrink:0}.meal-stock-line .step{flex-shrink:0}
      .meal-stock-section select{min-width:0;max-width:100%}
      .meal-portion-row{display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;margin:2px 0 6px}.meal-portion-mode{min-height:30px;font-size:12px;padding:4px 8px;white-space:nowrap}.meal-portion-equivalent{flex:1;min-width:0}
      .meal-stock-entry{border-bottom:1px solid var(--divider-color);padding:4px 0;min-width:0}.meal-stock-top{margin:0}.meal-stock-top .spacer{overflow-wrap:anywhere;min-width:0}.meal-stock-top input[type=checkbox]{width:18px;height:18px;flex-shrink:0}.meal-amount-controls{flex-wrap:wrap;margin:4px 0}.meal-amount-controls input[type=number]{width:68px;min-width:48px;box-sizing:border-box}.meal-alt-toggle{margin-left:auto}.meal-alt-choices{display:flex;flex-direction:column;gap:4px;padding:6px;border:1px solid var(--divider-color);border-radius:8px}.meal-alt-choices select{width:100%}.meal-alt-choices .row{margin:0;flex-wrap:wrap}
      .danger{color:var(--error-color,#db4437);border:1px solid var(--error-color,#db4437);background:var(--card-background-color)}
      .delete-confirm{display:flex;flex-direction:column;gap:12px;padding:12px}
      .location-bar{display:flex;gap:4px;overflow-x:auto;flex-shrink:0;padding:2px 0 4px;scrollbar-width:thin}
      .location-bar button{flex:1 0 auto;min-width:0;padding:7px 8px;font-size:12px}.location-bar button.active{background:var(--primary-color);color:var(--text-primary-color,#fff)}
      .recipe-catalog{display:flex;flex-direction:column;gap:8px}.recipe-filters{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}.recipe-filters input{grid-column:1/-1;width:100%}.recipe-filters select{min-width:0;width:100%}.recipe-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:6px;min-width:0}.recipe-list-count{grid-column:1/-1}.recipe-catalog{container-type:inline-size;min-width:0}.recipe-filters input,.recipe-filters select{box-sizing:border-box;min-width:0}.recipe-library-line{min-width:0}.recipe-library-line .rating-summary{flex-shrink:0;max-width:100%;margin:0}.recipe-library-line .rating-summary .small{display:none}.recipe-library-line .rating-stars{font-size:14px;letter-spacing:0}.recipe-library-line .recipe-catalog-row>.spacer{flex:1 1 130px}.recipe-library-line .recipe-catalog-row{flex-wrap:wrap;justify-content:space-between}.recipe-library-line .recipe-catalog-row>ha-icon{display:none}
      @container (min-width:686px){.recipe-filters{grid-template-columns:minmax(0,2fr) minmax(0,1fr) minmax(0,1fr)}.recipe-filters input{grid-column:auto}.recipe-library-line{border:1px solid var(--divider-color);border-radius:8px;overflow:hidden}.recipe-library-line .recipe-catalog-row{border-bottom:0}.recipe-library-line .recipe-plan-icon{border-radius:0 7px 7px 0}}
      @container (max-width:260px){.recipe-filters{grid-template-columns:minmax(0,1fr)}.recipe-library-line .recipe-catalog-row{padding:5px}.recipe-library-line .rating-stars{font-size:12px}}.recipe-library-line{display:flex;align-items:stretch;gap:4px}.recipe-library-line .recipe-catalog-row{flex:1;min-width:0}.recipe-plan-icon{width:44px;min-width:44px;padding:4px}.recipe-schedule{display:flex;flex-direction:column;gap:6px}.recipe-schedule input{width:100%}.recipe-schedule-notice{color:var(--success-color,#278846);font-weight:600}
      .recipe-stock-link{grid-column:1/-1;width:100%;min-width:0}.meal-registration{display:flex;flex-direction:column;gap:8px}.meal-registration .meal-stock-section{margin:0}.meal-registration .stock-edit-field textarea{width:100%;box-sizing:border-box}
      .recipe-product-fields{display:flex;flex-direction:column;gap:6px;margin-top:8px;min-width:0}.recipe-product-fields select{width:100%;min-width:0;box-sizing:border-box}.recipe-product-fields .spacer{overflow-wrap:anywhere}
      .recipe-edit-row{border:1px solid var(--divider-color);border-radius:8px;padding:8px}.recipe-quantity-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}.recipe-quantity-fields input{min-width:0;width:100%;box-sizing:border-box}.recipe-quantity-fields label{grid-column:1/-1}.recipe-quantity-fields input[type=checkbox]{width:auto}.recipe-servings .step{flex-shrink:0}
      .recipe-open{flex-shrink:0;display:flex;align-items:center;justify-content:center;min-width:36px;padding:7px}.recipe-open span:empty{display:none}
      .recipe-results{display:flex;flex-direction:column;gap:12px}.recipe-section{border-top:1px solid var(--divider-color);padding:10px 0}.recipe-section h3{margin:0 0 8px;font-size:15px}.recipe-section ul,.recipe-section ol{margin:0;padding-inline-start:24px}.recipe-section li{padding:4px 0;white-space:pre-wrap;overflow-wrap:anywhere}.recipe-notes{white-space:pre-wrap;overflow-wrap:anywhere}
      .recipe-catalog .recipe-list{display:flex;flex-direction:column;gap:0;min-width:0}.recipe-list-controls{display:flex;flex-direction:column;gap:6px;min-width:0}.recipe-search-row{margin:0}.recipe-search-row input{min-width:0;width:100%}.recipe-search-row select{max-width:42%;min-width:0}.recipe-sort-bar,.recipe-category-bar{display:flex;flex-wrap:wrap;gap:4px;align-items:stretch}.recipe-sort-button,.recipe-category-button{min-height:40px;font-size:12px;padding:5px 8px;display:flex;gap:4px;align-items:center;justify-content:center;flex:0 0 auto}.recipe-sort-button.active,.recipe-category-button.active{background:var(--primary-color);color:var(--text-primary-color,#fff);font-weight:600}.recipe-sort-button ha-icon{--mdc-icon-size:16px;flex-shrink:0}.recipe-sort-button .sort-direction{--mdc-icon-size:13px}.recipe-group-heading{display:flex;align-items:center;justify-content:space-between;background:var(--secondary-background-color);padding:7px 9px;border-radius:6px;margin:9px 0 2px;font-size:13px}.recipe-library-line.recipe-overview-row{border:0;border-bottom:1px solid var(--divider-color);border-radius:0;overflow:visible;gap:3px;align-items:center}.recipe-library-line.recipe-overview-row .recipe-catalog-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 8px;align-items:center;padding:8px 4px;min-height:52px;background:transparent;border:0;border-radius:0;flex:1;min-width:0;text-align:left}.recipe-name-cell{min-width:0;overflow-wrap:anywhere;line-height:1.35}.recipe-rating-cell{text-align:right;white-space:nowrap}.recipe-row-meta{grid-column:1/-1;display:flex;gap:8px;flex-wrap:wrap;color:var(--secondary-text-color);font-size:11px}.recipe-row-extra{display:none}.recipe-plan-icon{align-self:center;flex-shrink:0}.recipe-library-line .rating-summary{margin:0}
      @container (max-width:849px){.recipe-row-extra{display:flex;align-items:baseline;gap:4px;grid-column:1/-1;color:var(--secondary-text-color)}.recipe-row-extra strong{font-size:12px}}
      @container (min-width:560px){.recipe-library-line.recipe-overview-row .recipe-catalog-row{grid-template-columns:minmax(0,1fr) 100px minmax(100px,160px)}.recipe-row-meta{grid-column:auto;display:flex;flex-direction:column;gap:2px}.recipe-rating-cell{text-align:left}}
      .recipe-frequency-preference{display:flex;align-items:center;gap:5px;margin-left:auto;white-space:nowrap}.recipe-frequency-preference select{font-size:12px;min-height:36px;padding:4px 6px}.recipe-row-extra strong{font-size:14px;font-variant-numeric:tabular-nums}.recipe-row-extra .small{font-size:11px}
      @container (min-width:850px){.recipe-library-line.recipe-overview-row .recipe-catalog-row{grid-template-columns:minmax(0,1fr) 120px minmax(120px,170px) 48px}.recipe-row-extra{display:flex;flex-direction:column;gap:0;text-align:center;min-width:0;white-space:nowrap}.recipe-sort-bar{flex-wrap:nowrap}}
      @container (max-width:400px){.recipe-sort-button{flex:1 1 28%;font-size:11px;min-width:0}.recipe-sort-button ha-icon{--mdc-icon-size:14px}.recipe-category-button{font-size:11px;min-height:36px}.recipe-search-row select{max-width:42%}.recipe-library-line .rating-stars{font-size:12px;letter-spacing:0}}
      .recipe-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px}.recipe-stat{border:1px solid var(--divider-color);padding:8px;border-radius:8px;overflow-wrap:anywhere}.recipe-history,.recipe-catalog-row{display:flex;align-items:center;gap:8px;padding:8px;border-bottom:1px solid var(--divider-color)}.recipe-catalog-row{text-align:left;width:100%;height:auto}.recipe-catalog-row .spacer,.recipe-history .spacer{min-width:0;overflow-wrap:anywhere}
      .market-preview{overflow-wrap:anywhere}.market-preview img{object-fit:contain;background:white;border-radius:8px}
      .market-preview .stock-lock input{width:22px;accent-color:var(--primary-color)}
      .library-row{display:flex;align-items:center;gap:6px;border:1px solid var(--divider-color);border-radius:8px;padding:8px;min-height:48px;box-sizing:border-box}
      .library-row .spacer{min-width:0}.library-row button{flex-shrink:0;font-size:12px}
      .stock-edit-field textarea{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:8px;resize:vertical}
      .stock-edit-field select:disabled,.stock-edit-field input:disabled{opacity:.65}
      .stock-price-preview{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px 10px;border-radius:8px;background:var(--secondary-background-color);margin:8px 0}
      .stock-price-value{text-align:right;font-size:15px;font-variant-numeric:tabular-nums}
      @media(max-width:480px){.library-row{flex-wrap:wrap}.library-row .spacer{flex:1 0 100%}}
      @media(max-width:390px){.stock-edit-grid{grid-template-columns:1fr}}
      .card-version{font-size:10px;color:var(--secondary-text-color);white-space:nowrap;opacity:.8}
      .category-toolbar{display:flex;align-items:flex-start;gap:6px;min-width:0;height:78px}
      .category-toolbar .category-row{flex:1;min-width:0}
      .category-toolbar .mode-toggle{margin-inline-start:auto;flex-shrink:0;border-color:var(--divider-color)}
      .category-row{display:flex;gap:6px;height:78px;min-height:78px;box-sizing:border-box;overflow-x:auto;overflow-y:hidden;padding:1px 1px 8px;margin:0;overscroll-behavior-x:contain}
      .category-tile{width:64px;height:64px;flex:0 0 64px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;padding:4px;background:var(--secondary-background-color);background:color-mix(in srgb,var(--cat) 16%,var(--card-background-color));border:2px solid transparent}
      .category-tile.current{border-color:var(--cat);background:color-mix(in srgb,var(--cat) 27%,var(--card-background-color))}
      .category-tile ha-icon{color:var(--cat);--mdc-icon-size:22px;flex-shrink:0}
      .category-tile span{font-size:10px;font-weight:600;line-height:12px;white-space:pre-line;overflow-wrap:normal;word-break:normal;max-width:100%;text-align:center;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
      .category-tile{gap:3px;padding:3px}
      .product-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(112px,100%),1fr));gap:6px;margin:4px 0;align-items:start}
      .product-grid.manage-grid{grid-template-columns:repeat(auto-fill,minmax(min(154px,100%),1fr))}
      .product-tile{box-sizing:border-box;border:1px solid var(--divider-color);border-top:3px solid var(--cat);background:var(--secondary-background-color);background:color-mix(in srgb,var(--cat) 8%,var(--card-background-color));border-radius:12px;padding:10px;display:flex;flex-direction:column;gap:5px;min-width:0}
      .product-name{font-weight:600;font-size:13px;overflow-wrap:anywhere}
      .take-tile{height:146px;min-height:146px;align-items:center;justify-content:center;text-align:center;padding:5px;gap:2px;touch-action:manipulation}
      .take-tile .product-name{flex:0 0 32px;width:100%;height:32px;line-height:16px}
      .take-tile .take-count{flex:0 0 25px;line-height:25px}
      .take-tile .small{line-height:16px}
      .take-tile .stock-take-detail{width:100%;min-height:48px;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:1px;flex-shrink:0;overflow:hidden}
      .take-tile .stock-take-line{display:block;font-size:12px;line-height:15px;max-width:100%;white-space:normal;overflow-wrap:anywhere;color:var(--secondary-text-color);font-weight:500}
      .stock-derived-value{padding:0 10px 10px;line-height:1.5}
      .take-tile:active:not(:disabled){background:color-mix(in srgb,var(--cat) 32%,var(--card-background-color))}
      .take-tile.empty{opacity:.55}
      .take-count{font-size:22px;line-height:1.15;font-variant-numeric:tabular-nums}
      .stock-manage-list{display:flex;flex-direction:column;gap:5px;margin:4px 0}
      .stock-manage-row{box-sizing:border-box;height:88px;flex:0 0 88px;border:1px solid var(--divider-color);border-inline-start:4px solid var(--cat);border-radius:8px;padding:5px 8px;overflow:hidden;background:var(--card-background-color);background:color-mix(in srgb,var(--cat) 5%,var(--card-background-color))}
      .stock-manage-main{display:grid;grid-template-columns:minmax(0,1fr) minmax(48px,72px) 118px;align-items:center;gap:6px;height:44px}
      .stock-manage-label{min-width:0}
      .stock-manage-name{font-weight:600;font-size:13px;line-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
      .stock-manage-label .small,.stock-manage-amount .small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11px;line-height:15px}
      .stock-manage-amount{text-align:center;min-width:0}
      .stock-manage-number{display:block;font-size:19px;line-height:23px;font-variant-numeric:tabular-nums}
      .stock-manage-controls{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3px}
      .stock-manage-controls button{min-width:0;width:100%;height:38px;min-height:38px;padding:0;border-radius:8px}
      .stock-manage-controls ha-icon{--mdc-icon-size:19px}
      .stock-manage-extra{display:flex;align-items:center;justify-content:flex-end;gap:4px;height:29px;overflow:hidden}
      .stock-manage-extra .small{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11px}
      .stock-manage-extra button{min-height:28px;height:28px;font-size:11px;padding:2px 4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:45%}
      @media(max-width:400px){.stock-manage-row{padding-inline:5px}.stock-manage-main{grid-template-columns:minmax(0,1fr) 46px 108px;gap:4px}.stock-manage-extra{gap:2px}}
      .manage-tile{height:164px;overflow:hidden;padding:6px;gap:2px}
      .manage-tile > .count{font-size:20px;line-height:23px;flex-shrink:0}
      .tile-actions.three-controls{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3px;width:100%;margin:0;flex-shrink:0}
      .tile-actions.three-controls button{min-width:0;width:100%;min-height:36px;height:36px;padding:0}
      .three-controls ha-icon{--mdc-icon-size:20px}
      .manage-tile .product-name{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;line-height:15px;height:30px;flex:0 0 30px}
      .manage-tile > .small{height:16px;line-height:16px;flex:0 0 16px;white-space:nowrap;text-overflow:ellipsis;overflow:hidden}
      .tile-actions{display:flex;align-items:center;justify-content:center;gap:4px;margin-top:auto;flex-wrap:wrap}
      .tile-actions button{background:var(--card-background-color);min-width:44px}
      .tile-actions.three-controls button{min-width:0}
      .tile-links{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:2px;min-height:24px;flex:1;align-content:center;overflow:auto}
      .tile-links button{font-size:11px;min-height:28px;padding:2px 4px}
      .freezer-grid{grid-template-columns:repeat(auto-fill,minmax(min(158px,100%),1fr))}
      .freezer-tile{height:150px;min-height:150px;align-items:center;justify-content:center;text-align:center;padding:6px;gap:3px;touch-action:manipulation}
      .freezer-tile .product-name{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;line-height:1.2}
      .freezer-tile .small{font-size:11px;white-space:nowrap}
      .freezer-tile.has-note{height:auto;min-height:180px}.freezer-note{font-size:12px;line-height:1.3;white-space:normal;overflow-wrap:anywhere;color:var(--primary-text-color);font-weight:500;max-width:100%}
      .shopping-tile{height:92px;min-height:92px;align-items:center;justify-content:center;text-align:center;padding:6px;gap:3px;touch-action:manipulation}
      .shopping-tile ha-icon{color:var(--cat);--mdc-icon-size:22px;flex-shrink:0}
      .take-tile .product-name,.shopping-tile .product-name{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;line-height:16px}
      .shopping-tile .product-name{flex-shrink:0;max-height:32px}
      .take-tile .small,.shopping-status{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%;flex-shrink:0}
      input,select{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:8px;min-height:40px;box-sizing:border-box;max-width:100%}
    `;
    const card=this.node("ha-card");
    const a=this._state?.attributes;
    if(!a?.today||this._state.state==="unavailable") {
      const message=this._state?.dashboardWarning || (this._viewEntry?"Eetplanning laden…":"Eetplanning niet beschikbaar");
      card.append(this.node("div",message));
      this.commitRender(css,card,null); return;
    }
    if(this._state.dashboardWarning)card.append(this.node("div",dashboardWarning,"warn"));
    if(this.libraryCard){
      const head=this.node("div",undefined,"row head");head.append(this.icon("book-open-variant"),this.node("div",this.config.title||"Receptenbibliotheek","title spacer"));card.append(head);
      this.renderRecipeCatalog(card,a);this.commitRender(css,card,a);return;
    }
    const nav=this.node("div",undefined,"nav");
    for(const [tab,label] of [["today","Vandaag"],["week","Week"],["shopping","Boodschappen"]]) {
      const b=this.button(label,()=>this.openTab(tab),false,this.tab===tab?"active":"");
      b.setAttribute("aria-pressed",String(this.tab===tab)); nav.append(b);
    }
    const settings=this.button("",()=>{this.settingsTab="categories";this.settingsDraft=null;this.openPopup("settings");},false,"step");settings.append(this.icon("cog-outline"));settings.title="Algemene instellingen";settings.setAttribute("aria-label","Algemene instellingen");nav.append(settings);
    card.append(nav);
    if(this.error) card.append(this.node("div",this.error,"warn"));
    if(this.tab==="shopping") {
      this.renderShopping(card,a);
    } else if(this.tab==="week") {
      const t=a.today;
      card.append(this.button("Alle gerechten",()=>this.openRecipeCatalog(),false,"back full"));
      for(const x of a.rolling_week||(a.week||[]).filter(x=>x.date>=t.date)) {
        const line=this.node("div",undefined,"line");
        const row=this.node("div",undefined,"row week-meal-row");
        const info=this.node("div",undefined,"spacer");
        info.append(this.node("div",x.date===t.date?"Vandaag · "+this.fmt(x.date,true):this.fmt(x.date,true),"small"),this.node("div",(x.done?"✓ ":"")+(x.name||"Niet gepland")));
        if(x.from_freezer){const tag=this.node("div",undefined,"recipe-freezer-tag");tag.append(this.icon("snowflake"),this.node("span",x.servings+" porties uit vriezer"));info.append(tag);const extras=Object.keys(x.stock_amounts||{});if(extras.length)info.append(this.node("div","+ "+extras.join(", "),"small"));}
        else if(x.total_portions!=null)info.append(this.node("div",x.servings+" eten"+(x.planned_freezer_portions?" · "+x.planned_freezer_portions+" invriezen":"")+" · "+x.total_portions+" porties","small"));
        row.append(info);
        if(x.recipe_id){const detail=this.recipeButton(x.recipe_id,"",x.date);detail.title="Gerecht bekijken";detail.setAttribute("aria-label","Gerecht bekijken: "+x.name);row.append(detail);}
        const basket=this.mealBasket(x,t.date);if(basket)row.append(basket);
        const canSwap=Boolean(x.name)&&x.date>t.date&&!x.done&&!t.done&&!x.started&&!t.started;
        if(canSwap){
          const button=this.button("",()=>this.showSwap(x,t),false,"step week-swap");
          button.append(this.icon("swap-vertical"));button.title="Naar vandaag halen";button.setAttribute("aria-label","Naar vandaag halen: "+x.name);
          row.append(button);row.classList.add("week-hold");this.bindLongPress(row,()=>this.showSwap(x,t));
        }
        line.append(row);
        const rating=this.ratingSummary(x.rating); if(rating) line.append(rating);
        const link=this.link(x.recipe_url); if(link) line.append(link);
        const alert=this.mealAlert(x,t.date);if(alert)line.append(alert);
        const s=this.swapSelection;
        if(s&&s.second_date===x.date){
          const confirm=this.node("div",undefined,"week-confirm");
          confirm.append(this.node("strong","Naar vandaag halen?"),this.node("div","Vandaag: "+s.sourceName),this.node("div",this.fmt(s.second_date,true)+": "+(s.todayName||"Niet gepland"),"small"));
          const buttons=this.node("div",undefined,"row");
          buttons.append(this.button("Annuleren",()=>{this.swapSelection=null;this.error="";this.render();},false,"back spacer"),this.button(s.todayName?"Omwisselen":"Verplaatsen",()=>this.confirmSwap(),!canSwap,"primary spacer"));
          confirm.append(buttons);line.append(confirm);
        }
        card.append(line);
      }
    } else {
      const t=a.today;
      const canRegister=Boolean(t.recipe_id)&&t.requires_registration!==false&&!t.done;
      const head=this.node("div",undefined,"row head");
      const summary=this.node("div",undefined,"spacer");
      summary.append(this.node("div",this.fmt(t.date),"small"),this.node("div",t.name||"Niet gepland","title"));
      if(t.from_freezer){const tag=this.node("div",undefined,"recipe-freezer-tag");tag.append(this.icon("snowflake"),this.node("span",t.servings+" porties uit vriezer"));summary.append(tag);const extras=Object.keys(t.stock_amounts||{});if(extras.length)summary.append(this.node("div","+ "+extras.join(", "),"small"));}
      else if(t.total_portions!=null)summary.append(this.node("div",t.servings+" eten"+(t.planned_freezer_portions?" · "+t.planned_freezer_portions+" invriezen":"")+" · "+t.total_portions+" porties","small"));
      head.append(this.icon("silverware-fork-knife"),summary);
      if(!this.edit){if(t.recipe_id){const detail=this.recipeButton(t.recipe_id,"",t.date);detail.title="Gerecht bekijken";detail.setAttribute("aria-label","Gerecht bekijken: "+t.name);head.append(detail);}const basket=this.mealBasket(t,t.date);if(basket)head.append(basket);}
      card.append(head);
      if(!this.edit){const alert=this.mealAlert(t,t.date);if(alert)card.append(alert);}
      if(t.done) {
        const rating=this.ratingSummary(t.rating); if(rating) card.append(rating);
        card.append(this.node("div","✓ Maaltijd geregistreerd","line"),
          this.node("div","Morgen · "+(a.tomorrow?.name||"Niet gepland"),"small"));
      } else if(canRegister) {
        const actions=this.node("div",undefined,"today-actions");
        if(t.from_freezer){const take=this.button("",()=>this.call("take_planned_freezer",{date:t.date,recipe_id:t.recipe_id}),this.busy||t.freezer_taken,"today-action "+(t.freezer_taken?"thaw-done":"thaw-pending"));const label=this.node("span",undefined,"action-label");label.append(this.node("strong",t.freezer_taken?"Uit vriezer gehaald · afgeboekt":"Maaltijd uit vriezer halen"),this.node("span",t.servings+" porties","small"));for(const b of t.freezer_allocations||[]){if(b.note)label.append(this.node("span",b.note,"small"));}take.append(this.icon(t.freezer_taken?"check-circle":"snowflake"),label);actions.append(take);}
        for(const task of t.prep||[]) {
          const thaw=task.kind==="thaw_items";
          const b=this.button("",()=>this.call("set_prep_task",{date:t.date,recipe_id:t.recipe_id,kind:task.kind,item:task.item,done:!task.done}),this.busy,thaw?"today-action "+(task.done?"thaw-done":"thaw-pending"):"check-item"+(task.done?" checked":""));
          b.setAttribute("aria-pressed",String(task.done));
          if(thaw){
            const recorded=(t.stock_items||[]).some(x=>x.recorded&&x.usage?.source==="thaw"&&x.usage?.task===task.item);
            const label=this.node("span",undefined,"action-label");
            const heading=task.done?"Uit de vriezer gehaald":"Uit de vriezer halen";
            const detail=task.item+(task.done?(recorded?" · afgeboekt":" · niet afgeboekt"):(task.stock?" · direct afboeken":""));
            label.append(this.node("strong",heading),this.node("span",detail,"small"));
            const tail=this.icon(task.done?"undo":"chevron-right");tail.classList.add("action-tail");
            b.append(this.icon(task.done?"check-circle":"snowflake"),label,tail);
            b.title=task.done?"Ontdooitaak ongedaan maken":heading+": "+task.item;
            b.setAttribute("aria-label",b.title);
          }else{
            b.append(this.icon(task.done?"checkbox-marked":"checkbox-blank-outline"),this.node("span","Uit voorraad: "+task.item));
          }
          actions.append(b);
        }
        const rating=this.ratingSummary(t.rating); if(rating) card.append(rating);
        const link=this.link(t.recipe_url); if(link) card.append(link);
        const due=registrationDue(a.meal_registration_from);if(!due)this.scheduleRegistration(a.meal_registration_from);
        const register=this.button("",()=>this.openMealRegistration(t),this.busy,"today-action register-meal "+(due?"due":"waiting"));
        register.append(this.icon("clipboard-check-outline"),this.node("span","Maaltijd registreren"));
        actions.append(register);card.append(actions);
      } else if(t.name) {
        card.append(this.node("div","Morgen · "+(a.tomorrow?.name||"Niet gepland"),"small"));
      }
    }
    if(this.tab==="today"&&!this.edit) {
      const stockLink=this.button("",()=>this.openPopup("stock","all"),false,"today-action stock-primary");
      stockLink.append(this.icon("package-variant-closed"),this.node("span","Iets uit voorraad pakken"));
      card.insertBefore(stockLink,nav.nextSibling);
    }
    this.commitRender(css,card,a);
  }
}
class EetplanningRecipesCard extends EetplanningCard {
  constructor(){super();this.libraryCard=true;}
  static getStubConfig(){return {entity:"sensor.eetplanning_vandaag"};}
  getCardSize(){return 5;}
  getGridOptions(){return {columns:"full",rows:"auto"};}
}
function safeProductImage(value){
  if(typeof value!=="string"||!value)return null;
  try{const u=new URL(value);return u.protocol==="https:"&&!u.username&&!u.password?u.href:null;}catch{return null;}
}
function safeShoppingProductUrl(value){
  if(typeof value!=="string"||!value)return null;
  try{const u=new URL(value);return ["https:","http:"].includes(u.protocol)&&!u.username&&!u.password?u.href:null;}catch{return null;}
}
function shoppingProductReference(item,stock={},products={}){
  const norm=v=>String(v||"").trim().toLocaleLowerCase("nl").replace(/\s+/g," ");
  const money=v=>typeof v==="number"&&Number.isFinite(v)&&v>=0?v:null;
  const summary=norm(item.summary),[generic,...parts]=summary.split(" – "),suffix=parts.join(" – ");
  const conditional=suffix==="indien nodig";
  const specific=suffix&&!conditional;
  const key=conditional?generic:summary;
  const records=Object.values(products).filter(p=>p&&typeof p==="object");
  const names=p=>[p.name,p.product_text,...(Array.isArray(p.receipt_aliases)?p.receipt_aliases:[])].filter(Boolean).map(norm);
  const exact=records.filter(p=>names(p).includes(key));
  const stockNames=Object.keys(stock).filter(n=>norm(n)===(specific?generic:key));
  const article=stockNames.length===1?stock[stockNames[0]]:null;
  const linked=stockNames.length===1?records.filter(p=>p.stock_name===stockNames[0]):[];
  // A suffix can identify a different pack or brand. Never discard it just to find a price.
  const matchesSuffix=p=>{
    const tokens=suffix.split(" ").filter(Boolean);
    const hay=norm([p.name,p.brand,p.product_text,p.receipt_size_text,p.package_size!=null?p.package_size+" "+(p.unit||""):""].filter(Boolean).join(" "));
    return tokens.every(t=>hay.includes(t));
  };
  const candidates=exact.length?exact:specific?linked.filter(matchesSuffix):linked;
  const reference=p=>{
    const price=money(p.package_price),receipt=money(p.receipt_reference_price);
    const size=p.receipt_size_text||((p.package_size!=null&&p.unit&&!["stuk","pak","pot","bakje","verpakking","zak","fles","blik","doos"].includes(p.unit))?stockFmt(p.package_size)+" "+p.unit:"");
    const displayName=p.product_text||p.name||"";
    const brand=p.brand&&!norm(displayName).includes(norm(p.brand))?p.brand:"";
    const details=[brand,displayName,size&&!norm(displayName).includes(norm(size))?size:""].filter(Boolean).join(" · ");
    return {details,price:price??receipt,source:price!=null?"reference":receipt!=null?"receipt":null,imageUrl:safeProductImage(p.image_url),productUrl:safeShoppingProductUrl(p.product_url)};
  };
  if(candidates.length){
    const refs=candidates.map(reference);
    // Duplicate library records may describe the same item. Only collapse equivalent references.
    const distinct=new Set(refs.map(r=>JSON.stringify([norm(r.details),r.price,r.source])));
    if(distinct.size===1){
      const images=[...new Set(refs.map(r=>r.imageUrl).filter(Boolean))];
      const urls=[...new Set(refs.map(r=>r.productUrl).filter(Boolean))];
      return {...refs[0],imageUrl:images.length===1?images[0]:null,productUrl:urls.length===1?urls[0]:null};
    }
    return null;
  }
  if(!specific&&article&&linked.length===0){
    const price=money(article.package_price);
    const details=[article.brand&&!norm(article.product_text).includes(norm(article.brand))?article.brand:"",article.product_text].filter(Boolean).join(" · ");
    return details||price!=null?{details,price,source:price!=null?"reference":null}:null;
  }
  return null;
}
function shoppingQuantityTitle(item){
  const summary=String(item.summary||"").trim();
  if(/^\d+(?:[.,]\d+)?\s*(?:[×x]\s*|(?:kg|g|ml|l|liter|stuks?|potten?|pakken?|zakken?|bakjes?)\b)/i.test(summary))return summary;
  const lines=String(item.description||"").split(/\r?\n/).filter(l=>!/^Eetplanning-ID:/.test(l)&&!/^Groep:/i.test(l));
  const note=(lines[0]||"").replace(/^(?:maandag|dinsdag|woensdag|donderdag|vrijdag|zaterdag|zondag)(?: en (?:maandag|dinsdag|woensdag|donderdag|vrijdag|zaterdag|zondag))?\s+–\s*/i,"").trim();
  const auto=note.match(/^Automatische aanvulling:\s*(\d+)\s*[×x]\s*/i);
  if(auto)return auto[1]+" × "+summary;
  // Do not infer pack counts from recipe weights, partial packs or uncertain notes.
  const quantity=note.match(/^(circa\s+|ca\.\s*)?(\d+(?:[.,]\d+)?)\s*(kg|g|ml|liter|l|stuks?|potten?|pakken?|zakken?|bakjes?|blikken?|flessen?|dozen?|verpakkingen?|duopacks?|el|tl)(?=\s|[;,.()]|$)/i);
  if(!quantity)return summary;
  const [,approx,num,unit]=quantity;
  const count=/^(stuks?|potten?|pakken?|zakken?|bakjes?|blikken?|flessen?|dozen?|verpakkingen?|duopacks?)$/i.test(unit);
  return (approx?"ca. ":"")+num+(count?" × ":" "+unit+" · ")+summary;
}
function renderCentralSettings(owner,body,a){
  const n=(tag,text,cls)=>owner.node(tag,text,cls),button=(label,fn,disabled=false,cls="back")=>owner.button(label,fn,disabled,cls);
  const root=n("div",undefined,"popup-results central-settings"),cats=a.categories||{},profiles=a.store_profiles||{},order=[...(a.category_order||[])].filter(id=>cats[id]);
  const section=()=>n("section"),line=()=>n("div",undefined,"settings-line");
  const field=(label,value,update,type="text")=>{const w=n("label",undefined,"stock-edit-field");w.append(n("span",label,"small"));const input=n("input");input.type=type;input.value=value??"";input.oninput=()=>update(input.value);w.append(input);return w;};
  const choose=(label,options,value,update)=>{const w=n("label",undefined,"stock-edit-field"),s=n("select");s.setAttribute("aria-label",label);for(const [id,name] of options){const o=n("option",name);o.value=id;s.append(o);}s.value=value??"";s.onchange=e=>update(e.currentTarget.value);w.append(n("span",label,"small"),s);return w;};
  const catOptions=order.map(id=>[id,cats[id].name]),profileOptions=Object.entries(profiles).map(([id,p])=>[id,p.name]);
  const nav=line();
  for(const [id,label] of [["categories","Categorieën"],["locations","Locaties"],["profiles","Winkelprofielen"],["markets","Supermarkten"],["general","Algemeen"]])nav.append(button(label,()=>{owner.settingsTab=id;owner.settingsDraft=null;owner.render();},false,"back"+((owner.settingsTab||"categories")===id?" active":"")));
  root.append(nav);
  const moved=(list,i,d)=>{const next=[...list];[next[i],next[i+d]]=[next[i+d],next[i]];return next;};
  const call=async(op,payload,clear=false)=>{const ok=await owner.call(op,payload);if(ok&&clear){owner.settingsDraft=null;owner.render();}return ok;};
  const categoryRow=(id,i,route,save,edit)=>{const cat=cats[id],row=line();row.classList.add("category-setting");row.style.setProperty("--cat",cat.color);const symbol=owner.icon(cat.icon);symbol.style.color=cat.color;
    row.append(symbol,n("span",cat.name,"spacer"),button("↑",()=>save(moved(route,i,-1)),i===0,"step"),button("↓",()=>save(moved(route,i,1)),i===route.length-1,"step"));if(edit)row.append(button("Bewerk",edit));return row;};
  if(owner.settingsTab==="markets"){
    root.append(n("div","Na inschakelen kun je producten via een link bekijken en aanvullen in de productbibliotheek. Alleen op verzoek wordt een pagina opgehaald.","small"));
    for(const [id,provider] of Object.entries(a.supermarkets||{})){
      const row=line(),toggle=button(provider.enabled?"Uitschakelen":"Inschakelen",()=>call("set_supermarket",{supermarket:id,enabled:!provider.enabled}),false,provider.enabled?"back":"primary");
      toggle.setAttribute("aria-label",provider.name+" "+toggle.textContent.toLowerCase());
      row.append(n("strong",provider.name,"spacer"),n("span",provider.enabled?"Aan":"Uit","small"),toggle);
      root.append(row);
    }
  }else if((owner.settingsTab||"categories")==="categories"){
    root.append(n("div","Algemene volgorde · onafhankelijk van winkels","small"));
    order.forEach((id,i)=>root.append(categoryRow(id,i,order,route=>call("set_category_order",{category_order:route}),()=>{owner.settingsDraft={type:"category",id,...cats[id],replacement:""};owner.render();})));
    root.append(button("+ Categorie toevoegen",()=>{owner.settingsDraft={type:"category",name:"",icon:"tag-outline",color:"#78909c",replacement:""};owner.render();}));
    const d=owner.settingsDraft;
    if(d?.type==="category"){
      const box=section();box.append(n("strong",d.id?"Categorie bewerken":"Nieuwe categorie"),field("Naam",d.name,v=>d.name=v),field("MDI-icoon",d.icon,v=>d.icon=v),field("Kleur",d.color,v=>d.color=v,"color"));
      box.append(button("Opslaan",()=>call("upsert_category",{...(d.id?{category_id:d.id}:{}),name:d.name,icon:d.icon,color:d.color},true),false,"primary"),button("Annuleren",()=>{owner.settingsDraft=null;owner.render();}));
      if(d.id)box.append(choose("Vervangende categorie",[["","Geen (alleen indien ongebruikt)"],...catOptions.filter(([id])=>id!==d.id)],d.replacement,v=>d.replacement=v),button("Categorie verwijderen",()=>{if(window.confirm("Categorie verwijderen?"))call("delete_category",{category_id:d.id,replacement_category_id:d.replacement||null},true);},order.length<=1,"danger"));
      root.append(box);
    }
  }else if(owner.settingsTab==="locations"){
    const locs=Array.isArray(a.storage_location_records)?a.storage_location_records:[],ids=locs.map(l=>l.id);
    root.append(n("div","Opslaglocaties voor voorraad en deurtriggers · volgorde geldt voor alle kaarten","small"));
    if(!locs.length)root.append(n("div","Nog geen locaties.","small"));
    locs.forEach((loc,i)=>{const row=line();row.classList.add("category-setting");row.style.setProperty("--cat","var(--primary-color)");
      row.append(owner.icon(loc.icon||"map-marker-outline"),n("span",loc.name,"spacer"),
        button("↑",()=>call("set_storage_location_order",{location_order:moved(ids,i,-1)}),i===0,"step"),
        button("↓",()=>call("set_storage_location_order",{location_order:moved(ids,i,1)}),i===ids.length-1,"step"),
        button("Bewerk",()=>{owner.settingsDraft={type:"location",id:loc.id,name:loc.name,icon:loc.icon||"map-marker-outline",replacement:""};owner.render();}));
      root.append(row);});
    root.append(button("+ Locatie toevoegen",()=>{owner.settingsDraft={type:"location",name:"",icon:"map-marker-outline",replacement:""};owner.render();}));
    const d=owner.settingsDraft;
    if(d?.type==="location"){
      const box=section();box.append(n("strong",d.id?"Locatie bewerken":"Nieuwe locatie"),field("Naam",d.name,v=>d.name=v),field("MDI-icoon",d.icon,v=>d.icon=v));
      box.append(button("Opslaan",()=>call("upsert_storage_location",{...(d.id?{location_id:d.id}:{}),name:d.name,icon:d.icon},true),false,"primary"),button("Annuleren",()=>{owner.settingsDraft=null;owner.render();}));
      if(d.id){
        box.append(choose("Bij verwijderen, artikelen op deze locatie",[["","Niet verwijderen als in gebruik"],["__clear","Locatie leegmaken"],...locs.filter(l=>l.id!==d.id).map(l=>["loc:"+l.id,"Verplaatsen naar "+l.name])],d.replacement,v=>d.replacement=v),
          button("Locatie verwijderen",()=>{if(!window.confirm("Locatie verwijderen?"))return;const payload={location_id:d.id};if(d.replacement==="__clear")payload.replacement_location_id=null;else if(d.replacement)payload.replacement_location_id=d.replacement.slice(4);call("delete_storage_location",payload,true);},false,"danger"));
      }
      root.append(box);
    }
  }else if(owner.settingsTab==="general"){
    const box=section(),current=a.meal_registration_from||"";
    if(owner.settingsDraft?.type!=="general")owner.settingsDraft={type:"general",time:current};
    const d=owner.settingsDraft;
    box.append(n("strong","Maaltijd registreren"),n("div","Vanaf dit tijdstip valt de knop Maaltijd registreren op. Leeg laten: de knop valt altijd op.","small"),field("Registreren vanaf",d.time,v=>d.time=v,"time"));
    box.append(button("Opslaan",()=>call("set_preferences",{preferences:{meal_registration_from:(d.time||"").slice(0,5)||null}},true),false,"primary"));
    root.append(box);
  }else{
    const pid=profiles[owner.settingsProfile]?owner.settingsProfile:profiles[a.default_store_profile]?a.default_store_profile:profileOptions[0]?.[0],profile=profiles[pid];
    if(profileOptions.length)root.append(choose("Winkelprofiel",profileOptions,pid,v=>{owner.settingsProfile=v;owner.settingsDraft=null;owner.settingsReplacement="";owner.render();}));
    const add=line();add.append(button("+ Nieuw profiel",()=>{owner.settingsDraft={type:"profile",name:""};owner.render();}));
    if(profile)add.append(button("Dupliceren",()=>{owner.settingsDraft={type:"profile",name:profile.name+" kopie",source:pid};owner.render();}),button("Hernoemen",()=>{owner.settingsDraft={type:"profile",id:pid,name:profile.name};owner.render();}));root.append(add);
    if(owner.settingsDraft?.type==="profile"){
      const d=owner.settingsDraft,box=section();box.append(field("Profielnaam",d.name,v=>d.name=v),button("Opslaan",()=>call("upsert_store_profile",{...(d.id?{profile_id:d.id}:{}),...(d.source?{duplicate_from:d.source}:{}),name:d.name},true),false,"primary"),button("Annuleren",()=>{owner.settingsDraft=null;owner.render();}));root.append(box);
    }
    if(profile){
      const markets=Object.entries(a.supermarkets||{}).filter(([id,m])=>m.enabled||profile.supermarket===id);
      if(markets.length)root.append(choose("Supermarkt", [["","Geen koppeling"],...markets.map(([id,m])=>[id,m.name+(m.enabled?"":" (uit)")])],profile.supermarket||"",
        value=>call("upsert_store_profile",{profile_id:pid,supermarket:value||null})));
      root.append(button(pid===a.default_store_profile?"✓ Standaardprofiel":"Als standaard instellen",()=>call("set_default_store_profile",{profile_id:pid}),pid===a.default_store_profile));
      const route=[...new Set([...(profile.category_order||[]),...order])].filter(id=>cats[id]);root.append(n("strong","Winkelvolgorde"));
      route.forEach((id,i)=>root.append(categoryRow(id,i,route,next=>call("upsert_store_profile",{profile_id:pid,category_order:next}))));
      const overrides=profile.overrides||{},targetName=key=>key.startsWith("product:")?a.products?.[key.slice(8)]?.name||key:key.slice(key.indexOf(":")+1);
      const box=section();box.append(n("strong","Productafwijkingen"),n("div","Geldt alleen in dit profiel. 0 = normaal; lager eerst; 1000000 = als laatste.","small"));
      for(const [target,o] of Object.entries(overrides)){
        const row=line();row.append(n("span",targetName(target)+" · "+(cats[o.category_id]?.name||"Eigen categorie")+" · "+(o.position??"normaal"),"spacer"),button("Bewerk",()=>{owner.settingsDraft={type:"override",target,category_id:o.category_id||"",position:o.position??""};owner.render();}),button("×",()=>call("set_store_override",{profile_id:pid,target,category_id:null,position:null}),false,"step"));box.append(row);
      }
      box.append(button("+ Afwijking toevoegen",()=>{owner.settingsDraft={type:"override",target:"",category_id:"",position:""};owner.render();}));
      const d=owner.settingsDraft;
      if(d?.type==="override"){
        const targets=[...Object.keys(a.stock||{}).map(id=>["stock:"+id,"Voorraad · "+id]),...Object.entries(a.products||{}).map(([id,p])=>["product:"+id,"Product · "+p.name])].sort((a,b)=>a[1].localeCompare(b[1],"nl"));
        if(d.target&&!targets.some(([id])=>id===d.target))targets.unshift([d.target,targetName(d.target)]);
        box.append(choose("Product",[["","Kies artikel"],...targets],d.target,v=>d.target=v),choose("Afwijkende categorie",[["","Eigen categorie"],...catOptions],d.category_id,v=>d.category_id=v),field("Positie (optioneel)",d.position,v=>d.position=v,"number"),
          button("Opslaan",()=>call("set_store_override",{profile_id:pid,target:d.target,category_id:d.category_id||null,position:d.position===""?null:Number(d.position)},true),false,"primary"),button("Annuleren",()=>{owner.settingsDraft=null;owner.render();}));
      }
      root.append(box);
      const del=section();del.append(n("strong","Profiel verwijderen"));
      if(pid===a.default_store_profile&&profileOptions.length>1)del.append(choose("Nieuw standaardprofiel",[["","Kies profiel"],...profileOptions.filter(([id])=>id!==pid)],owner.settingsReplacement||"",v=>owner.settingsReplacement=v));
      del.append(button("Verwijderen",()=>{if(window.confirm("Winkelprofiel verwijderen?"))call("delete_store_profile",{profile_id:pid,replacement_profile_id:owner.settingsReplacement||null},true);},false,"danger"));root.append(del);
    }
  }
  body.append(root);
}
function centralCategoryName(a,id){return a.categories?.[id]?.name||null;}
function centralCategoryId(a,name){return Object.keys(a.categories||{}).find(id=>a.categories[id].name===name)||null;}
function homeCategoryNames(a){return (a.category_order||[]).map(id=>centralCategoryName(a,id)).filter(Boolean);}
function homeCategoryRank(a,name){const i=homeCategoryNames(a).indexOf(name);return i<0?10000+categoryOrder(name):i;}
function centralCategoryMeta(a,name){const record=a.categories?.[centralCategoryId(a,name)];return record?[record.icon,record.color]:eetplanningCategoryMeta(name);}
function shoppingNorm(value){return String(value||"").trim().toLocaleLowerCase("nl").replace(/\s+/g," ");}
function shoppingProfile(a,c,selected){
  const legacy=selected===undefined&&c.profile_id===undefined&&((Array.isArray(c.category_order)&&c.category_order.length)||Object.keys(c.category_map||{}).length);
  const id=selected!==undefined?(selected||a.default_store_profile||""):c.profile_id!==undefined?(c.profile_id||a.default_store_profile||""):legacy?"__legacy__":a.default_store_profile||"";
  return id==="__legacy__"?{id,profile:null,legacy:true}: {id,profile:a.store_profiles?.[id]||null,legacy:false};
}
function shoppingIdentity(item,a){
  const products=a.products||{},stock=a.stock||{},summary=shoppingNorm(item.summary),base=summary.split(" – ")[0];
  const link=a.shopping_item_links?.[item.uid],valid=link&&link.summary===item.summary;
  let productId=valid&&products[link.product_id]?link.product_id:null;
  let stockName=valid&&stock[link.stock_name]?link.stock_name:null;
  const stockMatches=Object.keys(stock).filter(n=>shoppingNorm(n)===summary||shoppingNorm(n)===base);
  if(!stockName&&stockMatches.length===1)stockName=stockMatches[0];
  const candidates=Object.entries(products).filter(([,p])=>[p.name,p.product_text,...(Array.isArray(p.receipt_aliases)?p.receipt_aliases:[])].some(n=>shoppingNorm(n)===summary||summary.endsWith(" – indien nodig")&&shoppingNorm(n)===base));
  const linked=stockName?Object.entries(products).filter(([,p])=>p.stock_name===stockName):[];
  // Explicit links, then stock, then manual classification, then exact names.
  const categoryOf=p=>p?.category_id||centralCategoryId(a,p?.category);
  const manual=a.shopping_categories?.[summary];
  let category=categoryOf(products[productId])||categoryOf(stock[stockName])||manual;
  if(!category&&candidates.length){
    const choices=[...new Set(candidates.map(([,p])=>categoryOf(p)))];
    if(choices.length===1&&choices[0])category=choices[0];
  }
  if(!productId&&candidates.length===1)productId=candidates[0][0];
  if(!productId&&linked.length===1)productId=linked[0][0];
  if(!stockName&&productId&&stock[products[productId]?.stock_name])stockName=products[productId].stock_name;
  return {category:centralCategoryName(a,category)?category:null,productId,stockName,summary};
}
function shoppingDisplayGroups(items,a={},c={},mode="store",selected){
  if(mode==="dish"){
    const groups=new Map();
    for(const item of items){
      const raw=(item.description||"").trim(),line=raw.split(/\r?\n/)[0],explicit=line.match(/^Groep:\s*(.+)$/i),day=line.match(/^(maandag|dinsdag|woensdag|donderdag|vrijdag|zaterdag|zondag)\s+–/i);
      const group=explicit?explicit[1].trim():day?day[1][0].toUpperCase()+day[1].slice(1):raw==="Vaste boodschappen"?raw:"Overige boodschappen";
      if(!groups.has(group))groups.set(group,[]);groups.get(group).push(item);
    }
    return [...groups];
  }
  const selection=shoppingProfile(a,c,selected);
  if(!a.categories||mode==="store"&&selection.legacy)return shoppingRouteGroups(items,a.stock||{},mode==="store"?c.category_map||{}:{},mode==="store"?c.category_order||[]:[]);
  const profile=mode==="store"?selection.profile:null,order=[...new Set([...(profile?.category_order||[]),...(a.category_order||[])])];
  const groups=new Map();
  for(const item of items){
    const id=shoppingIdentity(item,a),overrides=profile?.overrides||{};
    const override=overrides["product:"+id.productId]||overrides["stock:"+id.stockName]||overrides["name:"+id.summary]||{};
    const category=centralCategoryName(a,override.category_id)?override.category_id:id.category;
    const name=centralCategoryName(a,category)||"Onbekend";
    if(!groups.has(name))groups.set(name,[]);
    groups.get(name).push({item,position:override.position??0});
  }
  const rank=name=>{const i=order.indexOf(centralCategoryId(a,name));return i<0?99999:i;};
  return [...groups].sort(([x],[y])=>rank(x)-rank(y)||x.localeCompare(y,"nl")).map(([name,rows])=>[name,rows.sort((x,y)=>x.position-y.position).map(x=>x.item)]);
}
function shoppingRouteGroups(items,stock={},categoryMap={},route=[]){
  const norm=v=>String(v||"").trim().toLocaleLowerCase("nl");
  const groups=new Map(),lookup=new Map(Object.entries(stock).map(([name,value])=>[norm(name),value.category]));
  const overrides=new Map(Object.entries(categoryMap).map(([name,value])=>[norm(name),value]));
  for(const item of items){
    const summary=String(item.summary||""),base=summary.split(" – ")[0],key=norm(summary),short=norm(base);
    const group=overrides.get(key)||overrides.get(short)||lookup.get(key)||lookup.get(short)||"Onbekend";
    if(!groups.has(group))groups.set(group,[]);
    groups.get(group).push(item);
  }
  const rank=g=>{const i=route.findIndex(r=>norm(r)===norm(g));return i>=0?i:route.length+(g==="Onbekend"?9999:categoryOrder(g));};
  return [...groups].sort(([a],[b])=>rank(a)-rank(b)||a.localeCompare(b,"nl"));
}
function shoppingModeControls(owner,a,defaultMode){
  const n=(tag,text)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=text;return el;};
  const wrap=n("div");wrap.style.cssText="display:flex;gap:6px;flex-wrap:wrap;align-items:center;width:100%";
  const select=n("select");select.setAttribute("aria-label","Sorteermodus");
  for(const [id,name] of [["dish","Per gerecht"],["home","Categorievolgorde"],["store","Winkelvolgorde"]]){const opt=n("option",name);opt.value=id;select.append(opt);}
  select.value=owner.shoppingMode||owner.config.sort_mode||defaultMode;
  select.onchange=()=>{owner.shoppingMode=select.value;owner.render();};wrap.append(select);
  if(select.value==="store"){
    const profile=n("select");profile.setAttribute("aria-label","Winkelprofiel");
    const selection=shoppingProfile(a,owner.config,owner.shoppingProfileId);
    if(selection.legacy||owner.config.category_order?.length||Object.keys(owner.config.category_map||{}).length){const opt=n("option","Lokale kaartvolgorde");opt.value="__legacy__";profile.append(opt);}
    for(const [id,p] of Object.entries(a.store_profiles||{})){const opt=n("option",p.name+(id===a.default_store_profile?" (standaard)":""));opt.value=id;profile.append(opt);}
    if(!profile.options.length){const opt=n("option","Geen winkelprofiel");opt.value="";profile.append(opt);}
    if(![...profile.options].some(o=>o.value===selection.id)){const opt=n("option","Profiel niet beschikbaar");opt.value=selection.id;profile.append(opt);}
    profile.value=selection.id;profile.onchange=()=>{owner.shoppingProfileId=profile.value;owner.render();};wrap.append(profile);
  }
  return wrap;
}
function shoppingEditorRoute(config,stock={}){
  const valid=v=>typeof v==="string"&&v.trim()&&v!=="Alle";
  const values=[...(Array.isArray(config.category_order)?config.category_order:[]),...Object.values(stock).map(r=>r?.category).filter(valid),...Object.values(config.category_map||{}).filter(valid)];
  const saved=(Array.isArray(config.category_order)?config.category_order:[]).filter(valid);
  const known=[...new Set(values.filter(valid))];
  const ordered=[...new Set(saved)];
  return [...ordered,...known.filter(v=>!ordered.includes(v)).sort((a,b)=>categoryOrder(a)-categoryOrder(b)||a.localeCompare(b,"nl"))];
}
class EetplanningShoppingCardEditor extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});}
  setConfig(config){this.config={...config};this._state=dashboardState(this);this.render();}
  set hass(hass){
    const previous=this._state;
    this._hass=hass;
    this._state=dashboardState(this);
    if(previous!==this._state){
      const relevant=a=>[shoppingEditorRoute(this.config||{},a?.stock||{}),a?.store_profiles,a?.default_store_profile,a?.categories];
      if(!previous||JSON.stringify(relevant(previous.attributes))!==JSON.stringify(relevant(this._state?.attributes)))this.render();
    }
  }
  emit(changes){
    this.config={...this.config,...changes};
    this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:{...this.config}},bubbles:true,composed:true}));this.render();
  }
  render(){
    if(!this.config)return;
    const c=this.config,stock=this._state?.attributes?.stock||{};
    const route=shoppingEditorRoute(c,stock);
    const n=(tag,text,cls)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;};
    const css=n("style");css.textContent=`
      :host{display:block;color:var(--primary-text-color);font:inherit}
      .form{display:flex;flex-direction:column;gap:12px;padding:8px 0}
      label{display:flex;flex-direction:column;gap:4px;font-size:13px;font-weight:500}
      input,button{box-sizing:border-box;font:inherit;color:inherit;background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:8px;min-height:44px;padding:8px}
      input{width:100%}.hint{font-size:12px;color:var(--secondary-text-color);line-height:1.45}
      .heading{font-weight:650;font-size:16px;margin-top:8px}
      .route{display:flex;flex-direction:column;gap:5px}
      .row{display:flex;align-items:center;gap:8px;padding:5px 8px;border-radius:10px;background:color-mix(in srgb,var(--cat) 16%,var(--card-background-color));border-left:3px solid var(--cat)}
      .row ha-icon{color:var(--cat);--mdc-icon-size:22px}
      .name{flex:1;min-width:0;overflow-wrap:anywhere;font-weight:550}
      .num{font-size:12px;color:var(--secondary-text-color);min-width:18px}
      .row button{width:42px;flex-shrink:0;cursor:pointer;padding:4px}
      button:disabled{opacity:.35;cursor:default}
      button:focus-visible{outline:2px solid var(--primary-color)}
    `;
    const form=n("div",undefined,"form");
    const field=(label,key,fallback="")=>{
      const wrap=n("label",label),input=n("input");input.value=c[key]??fallback;
      input.onchange=()=>this.emit({[key]:input.value.trim()||fallback});wrap.append(input);return wrap;
    };
    form.append(field("Eetplanning-entiteit","entity","sensor.eetplanning_vandaag"),field("Boodschappenlijst (leeg voor centrale lijst)","shopping_entity"),
      field("Actieve winkelronde (optioneel)","active_entity"),field("Sessiesensor (optioneel)","session_sensor"),field("Startscript (optioneel)","start_script"),field("Stopscript (optioneel)","stop_script"),
      field("Statiegeldstatus (optioneel)","deposit_entity"),field("Bon gescand-script (optioneel)","deposit_confirm_script"),field("Geen bon-script (optioneel)","deposit_skip_script"));
    const data=this._state?.attributes||{};
    const picker=(label,key,options,value)=>{const w=n("label",label),sel=n("select");for(const [id,name] of options){const opt=n("option",name);opt.value=id;sel.append(opt);}sel.value=value;sel.onchange=()=>this.emit({[key]:sel.value});w.append(sel);form.append(w);};
    picker("Sorteermodus","sort_mode",[["store","Winkelvolgorde"],["home","Categorievolgorde"],["dish","Per gerecht"]],c.sort_mode||"store");
    const legacy=Boolean(c.category_order?.length||Object.keys(c.category_map||{}).length);
    picker("Winkelprofiel","profile_id",[["","Centraal standaardprofiel"],...(legacy?[["__legacy__","Bestaande lokale kaartvolgorde"]]:[]),...Object.entries(data.store_profiles||{}).map(([id,p])=>[id,p.name])],c.profile_id??(legacy?"__legacy__":""));
    if(legacy){form.append(n("div","Lokale instellingen blijven behouden. Kies expliciet een centraal profiel om de lokale volgorde te vervangen; de oorspronkelijke instellingen worden niet gewist.","hint"));}
    if(!legacy&&data.categories){this.shadowRoot.replaceChildren(css,form);return;}
    form.append(n("div","Winkelvolgorde","heading"),n("div","Zet de categorieën in de volgorde waarin je door de winkel loopt. De bovenste categorie wordt als eerste getoond. Nieuwe categorieën verschijnen onder de ingestelde volgorde.","hint"));
    const list=n("div",undefined,"route");
    const move=(i,delta)=>{const j=i+delta;if(j<0||j>=route.length)return;const next=[...route];[next[i],next[j]]=[next[j],next[i]];this.emit({category_order:next});};
    route.forEach((name,i)=>{
      const [symbol,color]=eetplanningCategoryMeta(name),row=n("div",undefined,"row"),icon=n("ha-icon");
      row.style.setProperty("--cat",color);icon.setAttribute("icon","mdi:"+symbol);
      row.append(n("span",String(i+1),"num"),icon,n("span",name,"name"));
      for(const [delta,label] of [[-1,"↑"],[1,"↓"]]){
        const b=n("button",label);b.type="button";b.disabled=i+delta<0||i+delta>=route.length;b.setAttribute("aria-label",name+(delta<0?" omhoog":" omlaag"));b.onclick=()=>move(i,delta);row.append(b);
      }
      list.append(row);
    });
    if(!route.length)list.append(n("div","Nog geen categorieën beschikbaar uit de voorraad.","hint"));
    form.append(list);
    const reset=n("button","Standaardvolgorde herstellen");reset.type="button";reset.onclick=()=>this.emit({category_order:[]});form.append(reset);
    this.shadowRoot.replaceChildren(css,form);
  }
}
class EetplanningShoppingCard extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this.items=null;this.request=0;this.loading=false;this.busy=false;this.error="";this.showDone=false;}
  static getStubConfig(){return {entity:"sensor.eetplanning_vandaag"};}
  get shoppingEntity(){return this.config?.shopping_entity||this._hass?.states[this.config?.entity||"sensor.eetplanning_vandaag"]?.attributes?.shopping_entity||"todo.eetplanning_boodschappen";}
  static getConfigElement(){return document.createElement("eetplanning-shopping-card-editor");}
  setConfig(config){
    this.config={...EetplanningShoppingCard.getStubConfig(),...config};
    this._state=dashboardState(this);
    this.request++;this.items=null;this.loading=false;this.error="";this.showDone=false;
    this.render();if(this._hass&&this.isConnected)this.refresh();
  }
  connectedCallback(){this.refresh();this.poll=setInterval(()=>{if(document.visibilityState!=="hidden"&&!this.busy)this.refresh();},15000);}
  disconnectedCallback(){clearInterval(this.poll);this.request++;this.loading=false;}
  set hass(hass){
    const old=this._hass,oldList=this.shoppingEntity;
    this._hass=hass;if(!this.config)return;
    const switched=oldList!==this.shoppingEntity;
    if(switched){this.request++;this.items=null;this.loading=false;this.error="";}
    const previous=this._state;
    this._state=dashboardState(this);
    const c=this.config,changed=id=>id&&old?.states[id]!==hass.states[id];
    if(switched||changed(this.shoppingEntity)||changed(c.session_sensor)){if(this.isConnected)this.refresh();}
    if(!old||previous!==this._state||changed(c.active_entity)||changed(c.session_sensor)||changed(c.deposit_entity))this.render();
  }
  getCardSize(){return 8;}
  getGridOptions(){return {columns:"full",rows:"auto"};}
  async refresh(){
    if(!this._hass||!this.config||!this.isConnected||this.loading)return;
    const entity=this.shoppingEntity,token=++this.request;
    this.loading=true;if(!this.items)this.render();
    try{
      const response=await this._hass.callWS({type:"call_service",domain:"todo",service:"get_items",target:{entity_id:entity},service_data:{status:["needs_action","completed"]},return_response:true});
      if(token!==this.request)return;
      const rows=(response.response||response)[entity]?.items;
      if(!Array.isArray(rows))throw Error("Boodschappenlijst niet beschikbaar");
      const changed=JSON.stringify(rows)!==JSON.stringify(this.items)||!!this.error;
      this.items=rows;this.error="";this.loading=false;if(changed)this.render();
    }catch(e){if(token===this.request){this.error=e.message||String(e);this.loading=false;this.render();}}
  }
  async action(domain,service,data,target){
    if(this.busy||!this._hass)return;
    this.busy=true;this.error="";this.render();
    try{await this._hass.callService(domain,service,data,target);
      if(domain==="todo"){this.request++;this.loading=false;await this.refresh();}
    }catch(e){this.error=e.message||String(e);}
    finally{this.busy=false;this.render();}
  }
  script(id){if(typeof id==="string"&&id.startsWith("script."))this.action("script","turn_on",{}, {entity_id:id});}
  render(){
    if(!this.config)return;
    const c=this.config,h=this._hass,states=h?.states||{},active=c.active_entity?states[c.active_entity]?.state==="on":false,
      snapshot=states[c.session_sensor]?.attributes||{},ignored=new Set(active&&Array.isArray(snapshot.ignored_completed)?snapshot.ignored_completed:[]),
      rows=this.items||[],open=rows.filter(x=>x.status==="needs_action"),done=active?rows.filter(x=>x.status==="completed"&&!ignored.has(x.uid)):[],
      total=open.length+done.length,percentage=total?Math.round(done.length/total*100):0;
    const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
    const icon=name=>{const n=node("ha-icon");n.setAttribute("icon","mdi:"+name);return n;};
    const button=(label,fn,cls="",disabled=false)=>{const n=node("button",label,cls);n.type="button";n.disabled=this.busy||disabled;n.onclick=fn;return n;};
    const css=node("style");css.textContent=`
      :host{display:block;color:var(--primary-text-color);font-family:inherit}
      ha-card{padding:14px;box-sizing:border-box;display:flex;flex-direction:column;gap:12px}
      .header,.controls,.progress-label{display:flex;align-items:center;justify-content:space-between;gap:8px}
      h2{margin:0;font-size:23px;font-weight:650}.sub{color:var(--secondary-text-color);font-size:12px}
      button{font:inherit;color:inherit;cursor:pointer;border:0;border-radius:10px;min-height:44px;background:var(--secondary-background-color);padding:8px 12px}
      select{font:inherit;color:inherit;background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:8px;min-height:40px;padding:6px;max-width:100%}
      button:disabled{opacity:.55;cursor:default}button:focus-visible{outline:2px solid var(--primary-color)}
      .warning{background:color-mix(in srgb,#e7a525 13%,var(--card-background-color));border:1px solid #e7a52580;border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:8px}
      .warning-title{display:flex;align-items:center;gap:8px;font-weight:650}.warning-title ha-icon{color:#e7a525}
      .progress{height:8px;border-radius:10px;overflow:hidden;background:var(--divider-color)}.progress>div{height:100%;background:var(--primary-color);transition:width .2s}
      .section{font-size:13px;font-weight:650;color:var(--secondary-text-color);margin:7px 0 0}.group{display:flex;flex-direction:column;gap:4px}
      .category-header{display:flex;align-items:center;gap:8px;border-radius:10px;padding:9px 10px;margin:6px 0 1px;border-left:3px solid var(--cat);background:color-mix(in srgb,var(--cat) 18%,var(--card-background-color));color:var(--primary-text-color);font-size:14px;font-weight:650}
      .category-header ha-icon{color:var(--cat);--mdc-icon-size:22px;flex-shrink:0}.category-header .category-name{flex:1;min-width:0;overflow-wrap:anywhere}.category-header .category-count{font-size:12px;color:var(--secondary-text-color)}
      .group.categorized .item ha-icon{color:var(--cat)}
      .item{display:flex;align-items:center;gap:12px;text-align:left;width:100%;min-height:56px;background:var(--secondary-background-color)}
      .item ha-icon{--mdc-icon-size:26px;flex-shrink:0;color:var(--primary-color)}.item-text{flex:1;min-width:0;display:flex;flex-direction:column;gap:3px;overflow-wrap:anywhere}.item-price{flex-shrink:0;display:flex;flex-direction:column;align-items:flex-end;gap:2px;white-space:nowrap;font-variant-numeric:tabular-nums}.item-price strong{font-size:15px;font-weight:650}.item-price small{font-size:10px;color:var(--secondary-text-color)}
      .shopping-item-row{display:flex;align-items:center;gap:6px;background:var(--secondary-background-color);border-radius:10px}
      .shopping-item-row .item{flex:1;min-width:0;width:auto;background:transparent}
      .shopping-photo-link{display:flex;align-items:center;justify-content:center;flex:0 0 52px;min-height:56px;padding:4px;box-sizing:border-box;border-radius:8px;position:relative}
      .shopping-photo-link:focus-visible{outline:2px solid var(--primary-color);outline-offset:-2px}
      .shopping-product-photo{width:48px;height:48px;flex:0 0 48px;object-fit:contain;background:#fff;border-radius:6px}
      .shopping-photo-link .photo-link-indicator{position:absolute;bottom:2px;right:2px;background:var(--card-background-color);color:var(--primary-color);border-radius:4px;--mdc-icon-size:14px;padding:2px}
      .name{font-size:16px;font-weight:550;line-height:1.35}.note{font-size:12px;color:var(--secondary-text-color);line-height:1.35;white-space:pre-line}
      .done .name{text-decoration:line-through;color:var(--secondary-text-color)}.done{min-height:48px}.done-toggle{display:flex;align-items:center;justify-content:space-between;width:100%}
      .error{color:var(--error-color,#d44343);font-size:13px}.refresh{min-width:44px}.controls button{flex:1}
    `;
    const card=node("ha-card"),head=node("div",undefined,"header"),heading=node("div");
    heading.append(node("h2","Boodschappen"),node("div",open.length+" nog te halen"+(active?" · Winkelronde actief":""),"sub"));
    const refresh=button("",()=>this.refresh(),"refresh",this.loading);refresh.append(icon("refresh"));refresh.setAttribute("aria-label","Vernieuwen");head.append(heading,refresh);card.append(head);
    if(active){
      const label=node("div",undefined,"progress-label");label.append(node("span",done.length+" van "+total+" afgevinkt","sub"),node("strong",percentage+"%"));
      const bar=node("div",undefined,"progress"),fill=node("div");fill.style.width=percentage+"%";bar.append(fill);card.append(label,bar);
      const pending=!c.deposit_entity||states[c.deposit_entity]?.state==="on";
      if(pending){
        const warning=node("div",undefined,"warning"),title=node("div",undefined,"warning-title");title.append(icon("receipt-text-outline"),node("span","Statiegeldbon scannen!"));warning.append(title);
        if(c.deposit_confirm_script||c.deposit_skip_script){
          const actions=node("div",undefined,"controls");
          if(c.deposit_confirm_script)actions.append(button("Bon gescand",()=>this.script(c.deposit_confirm_script)));
          if(c.deposit_skip_script)actions.append(button("Geen bon",()=>this.script(c.deposit_skip_script)));
          warning.append(actions);
        }
        card.append(warning);
      }
    }
    if(this._state?.dashboardWarning)card.append(node("div",dashboardWarning,"error"));
    if(this._state?.dashboardPending){
      card.append(node("div","Eetplanning laden…","sub"));
      this.shadowRoot.replaceChildren(css,card);
      return;
    }
    const categoryData=this._state?.attributes||{};
    card.append(shoppingModeControls(this,categoryData,"store"));
    if(this.error)card.append(node("div",this.error,"error"));
    if(!this.items)card.append(node("div",this.error?"Probeer opnieuw te laden.":"Boodschappen ophalen…","sub"));
    const itemButton=(item,completed=false)=>{
      const b=button("",()=>this.action("todo","update_item",{item:item.uid,status:completed?"needs_action":"completed"},{entity_id:this.shoppingEntity}),"item"+(completed?" done":""),!item.uid||!!this.error);
      b.setAttribute("role","checkbox");b.setAttribute("aria-checked",String(completed));b.append(icon(completed?"checkbox-marked":"checkbox-blank-outline"));
      const label=node("div",undefined,"item-text");label.append(node("span",shoppingQuantityTitle(item),"name"));
      const note=String(item.description||"").split(/\r?\n/).filter(l=>!/^Eetplanning-ID: [a-f0-9]{32}$/.test(l)&&!/^Groep:\s*/i.test(l)&&l!=="Vaste boodschappen").join("\n").trim();
      const metadata=categoryData;
      const reference=shoppingProductReference(item,metadata.stock||{},metadata.products||{});
      let photoLink=null;
      if(reference?.imageUrl&&!completed){
        const photo=node("img",undefined,"shopping-product-photo");photo.alt="";photo.loading="lazy";photo.decoding="async";photo.referrerPolicy="no-referrer";
        if(reference.productUrl){
          photoLink=node("a",undefined,"shopping-photo-link");photoLink.href=reference.productUrl;photoLink.target="_blank";photoLink.rel="noopener noreferrer";
          photoLink.setAttribute("aria-label","Open productpagina: "+item.summary);photoLink.title="Productpagina openen";
          const indicator=icon("open-in-new");indicator.classList.add("photo-link-indicator");
          photoLink.append(photo,indicator);
          photo.onerror=()=>{photo.remove();};
        }else{photo.onerror=()=>photo.remove();b.append(photo);}
        photo.src=reference.imageUrl;
      }
      if(reference?.details&&reference.details.trim().toLocaleLowerCase("nl")!==String(item.summary||"").trim().toLocaleLowerCase("nl")&&!completed)label.append(node("span",reference.details,"note"));
      if(note&&!completed)label.append(node("span",note,"note"));b.append(label);
      if(reference?.price!=null&&!completed){
        const price=node("div",undefined,"item-price");price.append(node("strong",new Intl.NumberFormat("nl-NL",{style:"currency",currency:"EUR"}).format(reference.price)),node("small",reference.source==="receipt"?"bonprijs":"richtprijs"));
        price.title=reference.source==="receipt"?"Laatst bekende bonreferentie; geen actuele winkelprijs gegarandeerd":"Opgeslagen prijs per aankoopverpakking; geen actuele winkelprijs gegarandeerd";b.append(price);
      }
      if(photoLink){const row=node("div",undefined,"shopping-item-row");row.append(b,photoLink);return row;}
      return b;
    };
    for(const [name,items] of shoppingDisplayGroups(open,categoryData,c,this.shoppingMode||c.sort_mode||"store",this.shoppingProfileId)){
      const [symbol,color]=centralCategoryMeta(categoryData,name),group=node("div",undefined,"group categorized"),header=node("div",undefined,"category-header");
      group.style.setProperty("--cat",color);header.append(icon(symbol),node("span",name,"category-name"),node("span",String(items.length),"category-count"));group.append(header);
      for(const item of items)group.append(itemButton(item));card.append(group);
    }
    if(this.items&&!open.length)card.append(node("div","Alles afgevinkt!","section"));
    if(active&&done.length){
      const toggle=button("",()=>{this.showDone=!this.showDone;this.render();},"done-toggle");toggle.append(node("span","Afgevinkt ("+done.length+")"),icon(this.showDone?"chevron-up":"chevron-down"));toggle.setAttribute("aria-expanded",String(this.showDone));card.append(toggle);
      if(this.showDone){const group=node("div",undefined,"group");for(const item of done)group.append(itemButton(item,true));card.append(group);}
    }
    if(active&&c.stop_script||!active&&c.start_script){const controls=node("div",undefined,"controls");controls.append(active?button("Winkelronde stoppen",()=>{if(window.confirm("Winkelronde stoppen?"))this.script(c.stop_script);}):button("Winkelronde starten",()=>this.script(c.start_script)));card.append(controls);}
    this.shadowRoot.replaceChildren(css,card);
  }
}

if(!customElements.get("eetplanning-shopping-card-editor")) customElements.define("eetplanning-shopping-card-editor",EetplanningShoppingCardEditor);
if(!customElements.get("eetplanning-shopping-card")) customElements.define("eetplanning-shopping-card",EetplanningShoppingCard);
if(!customElements.get("eetplanning-card-editor")) customElements.define("eetplanning-card-editor",EetplanningCardEditor);
if(!customElements.get("eetplanning-card")) customElements.define("eetplanning-card",EetplanningCard);
if(!customElements.get("eetplanning-recipes-card")) customElements.define("eetplanning-recipes-card",EetplanningRecipesCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(x=>x.type==="eetplanning-card")) window.customCards.push({type:"eetplanning-card",name:"Eetplanning",description:"Vandaag, weekmenu, boodschappen en vriezervoorraad"});

if(!window.customCards.some(x=>x.type==="eetplanning-recipes-card")) window.customCards.push({type:"eetplanning-recipes-card",name:"Eetplanning – Receptenbibliotheek",description:"Recepten zoeken, bekijken en inplannen"});

if(!window.customCards.some(x=>x.type==="eetplanning-shopping-card")) window.customCards.push({type:"eetplanning-shopping-card",name:"Eetplanning – Winkelmodus",description:"Mobiele boodschappenlijst met grote afvinkknoppen en winkelroute"});
