class EetplanningCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"});
    this.rating = null;
    this.portions = 0;
    this.edit = false;
    this.tab = "today";
    this.busy = false;
    this.error = "";
  }
  static getStubConfig() { return {entity: "sensor.eetplanning_vandaag"}; }
  setConfig(config) { this.config = {...EetplanningCard.getStubConfig(), ...config}; this.render(); }
  set hass(value) {
    this._hass = value;
    const state = value.states[this.config?.entity];
    if (state === this._state) return;
    this._state = state;
    const t = state?.attributes?.today;
    const key = t ? t.date + ":" + t.recipe_id + ":" + t.name : "";
    if (key !== this.key) {
      this.key = key; this.rating = null; this.portions = 0; this.edit = false; this.error = "";
    }
    this.render();
  }
  getCardSize() { return 4; }
  getGridOptions() { return {columns: 12, rows: "auto", min_columns: 6}; }
  node(tag, text, cls) {
    const n = document.createElement(tag);
    if (text !== undefined) n.textContent = text;
    if (cls) n.className = cls;
    return n;
  }
  button(text, fn, disabled=false, cls="") {
    const b = this.node("button", text, cls);
    b.disabled = disabled || this.busy;
    b.addEventListener("click", fn);
    return b;
  }
  async call(service, payload) {
    if (this.busy) return;
    this.busy = true; this.error = ""; this.render();
    try { await this._hass.callService("eetplanning", service, {payload}); }
    catch (e) { this.error = e.message || String(e); }
    finally { this.busy = false; this.render(); }
  }
  render() {
    if (!this.shadowRoot || !this.config) return;
    const css = this.node("style");
    css.textContent = "ha-card{padding:14px;box-sizing:border-box} .row{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0}.spacer{flex:1}.title{font-size:20px;font-weight:600;line-height:1.2}.small{font-size:12px;color:var(--secondary-text-color)}button{font:inherit;min-height:44px;min-width:44px;border-radius:10px;border:1px solid var(--divider-color);background:var(--secondary-background-color);color:var(--primary-text-color);padding:6px 12px;cursor:pointer}button:disabled{opacity:.5;cursor:default}.primary,.active{background:var(--primary-color);color:var(--text-primary-color,white);border-color:transparent}.stars button{padding:4px;flex:1;font-size:26px;min-width:30px;color:var(--secondary-text-color)}.stars button.selected{color:#e6ad32}.full{width:100%}.line{padding:8px 0;border-bottom:1px solid var(--divider-color)}.warn{color:var(--warning-color,#e4a126)}";
    const card = this.node("ha-card");
    const a = this._state?.attributes;
    if (!a?.today || this._state.state === "unavailable") {
      card.append(this.node("div","Eetplanning niet beschikbaar"));
      this.shadowRoot.replaceChildren(css,card); return;
    }
    const nav = this.node("div",undefined,"row");
    for (const [tab,label] of [["today","Vandaag"],["week","Week"],["freezer","Vriezer"]])
      nav.append(this.button(label,()=>{this.tab=tab;this.render();},false,this.tab===tab?"active":""));
    card.append(nav);
    if (a.expiring?.length) {
      const n = a.expiring.reduce((s,x)=>s+x.portions,0);
      card.append(this.button(n+" portie(s) binnenkort op",()=>{this.tab="freezer";this.render();},false,"warn full"));
    }
    if (this.error) card.append(this.node("div",this.error,"warn"));
    if (this.tab==="week") {
      for (const x of a.week || []) {
        const line = this.node("div",undefined,"line");
        line.append(this.node("div",x.date,"small"),this.node("div",(x.done?"✓ ":"")+(x.name||"Niet gepland")));
        card.append(line);
      }
    } else if (this.tab==="freezer") {
      if (!a.freezer?.length) card.append(this.node("div","Geen porties op voorraad"));
      for (const x of a.freezer || []) {
        const line = this.node("div",undefined,"line");
        line.append(this.node("div",x.name+" · "+x.portions+" portie(s)"),this.node("div","Ingevroren "+x.frozen_on+" · richtdatum "+x.quality_date,"small"));
        line.append(this.button("1 portie eruit",()=>this.call("consume_freezer",{batch_id:x.batch_id,portions:1})));
        card.append(line);
      }
    } else {
      const t=a.today;
      card.append(this.node("div",t.date,"small"),this.node("div",t.name||"Niet gepland","title"));
      if(t.done) {
        card.append(this.node("div","✓ Maaltijd geregistreerd","line"));
        card.append(this.node("div","Morgen · "+(a.tomorrow?.name||"Niet gepland"),"small"));
      } else if (t.name) {
        if (this.edit || a.after_dinner) {
          if(t.recipe_id) {
            if(t.rating == null) {
              card.append(this.node("div","Beoordeling (optioneel)","small"));
              const stars=this.node("div",undefined,"row stars");
              for(let i=1;i<=5;i++) {
                const b=this.button(i<=this.rating?"★":"☆",()=>{this.rating=i;this.render();},false,i<=this.rating?"selected":"");
                b.setAttribute("aria-label",i+" sterren"); stars.append(b);
              }
              card.append(stars);
            }
            const row=this.node("div",undefined,"row");
            row.append(this.node("span","Invriezen"),this.node("span",undefined,"spacer"),
              this.button("−",()=>{this.portions--;this.render();},this.portions===0),
              this.node("strong",String(this.portions)),
              this.button("+",()=>{this.portions++;this.render();},this.portions>=100));
            card.append(row);
          }
          card.append(this.button("Maaltijd afronden",()=>this.call("finish_meal",{date:t.date,recipe_id:t.recipe_id,rating:t.recipe_id?this.rating:null,portions:t.recipe_id?this.portions:0}),false,"primary full"));
        } else {
          if(t.rating) card.append(this.node("div","★ "+t.rating+"/5","small"));
          card.append(this.button("Maaltijd afronden",()=>{this.edit=true;this.render();},false,"full"));
        }
      }
    }
    this.shadowRoot.replaceChildren(css,card);
  }
}
if(!customElements.get("eetplanning-card")) customElements.define("eetplanning-card",EetplanningCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(x=>x.type==="eetplanning-card")) window.customCards.push({type:"eetplanning-card",name:"Eetplanning",description:"Vandaag, weekmenu en vriezervoorraad"});
