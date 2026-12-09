class EetplanningCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.resetForm();
    this.tab="today";
    this.busy=false;
    this.error="";
  }
  resetForm() { this.rating=null; this.portions=0; this.edit=false; this.details=false; }
  static getStubConfig() { return {entity:"sensor.eetplanning_vandaag"}; }
  setConfig(config) {
    this.config={...EetplanningCard.getStubConfig(),...config};
    this._state=this._hass?.states[this.config.entity];
    this.resetForm(); this.render();
  }
  set hass(value) {
    this._hass=value;
    const state=value.states[this.config?.entity];
    if(state===this._state) return;
    this._state=state;
    const t=state?.attributes?.today;
    const key=t ? t.date+":"+t.recipe_id+":"+t.name : "";
    if(key!==this.key || t?.done) {
      this.key=key; this.resetForm(); this.error="";
    }
    this.render();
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
    b.addEventListener("click",fn); return b;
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
  async call(service,payload) {
    if(this.busy) return;
    this.busy=true; this.error=""; this.render();
    try {
      await this._hass.callService("eetplanning",service,{payload});
      if(service==="finish_meal") this.resetForm();
    } catch(e) { this.error=e.message||String(e); }
    finally { this.busy=false; this.render(); }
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
      .nav button.active{background:var(--ha-card-background,var(--card-background-color));color:var(--primary-text-color);font-weight:600;box-shadow:0 1px 3px #00000012}
      .primary{background:color-mix(in srgb,var(--primary-color) 15%,var(--card-background-color));color:var(--primary-text-color);font-weight:600}
      .stars{gap:4px}
      .stars button{padding:0;flex:1;min-width:0;font-size:24px;color:var(--disabled-text-color,var(--secondary-text-color))}
      .stars button.selected{color:var(--state-icon-active-color,#e4a126)}
      .full{width:100%;margin-top:8px}
      .line{padding:8px 0;border-bottom:1px solid var(--divider-color)}
      .line:last-child{border-bottom:0}
      .warn{color:var(--warning-color,#e4a126)}
      .back{background:transparent;color:var(--secondary-text-color);padding:0 6px}
      .step{min-width:44px;padding:0;font-size:20px}
      .count{min-width:24px;text-align:center;font-variant-numeric:tabular-nums}
      a.link{display:flex;align-items:center;gap:6px;text-decoration:none;color:var(--primary-color);font-size:13px}
      a.link ha-icon{--mdc-icon-size:17px}
      .ingredients{margin:4px 0;padding-inline-start:18px;font-size:13px}
    `;
    const card=this.node("ha-card");
    const a=this._state?.attributes;
    if(!a?.today||this._state.state==="unavailable") {
      card.append(this.node("div","Eetplanning niet beschikbaar"));
      this.shadowRoot.replaceChildren(css,card); return;
    }
    const nav=this.node("div",undefined,"nav");
    const total=(a.freezer||[]).reduce((sum,x)=>sum+x.portions,0);
    for(const [tab,label] of [["today","Vandaag"],["week","Week"],["freezer",total?"Vriezer · "+total:"Vriezer"]]) {
      const b=this.button(label,()=>{this.tab=tab;this.render();},false,this.tab===tab?"active":"");
      b.setAttribute("aria-pressed",String(this.tab===tab)); nav.append(b);
    }
    card.append(nav);
    if(a.expiring?.length) {
      const n=a.expiring.reduce((sum,x)=>sum+x.portions,0);
      card.append(this.button(n+" portie(s) binnenkort op",()=>{this.tab="freezer";this.render();},false,"warn full"));
    }
    if(this.error) card.append(this.node("div",this.error,"warn"));
    if(this.tab==="week") {
      for(const x of a.week||[]) {
        const line=this.node("div",undefined,"line");
        line.append(this.node("div",this.fmt(x.date,true),"small"),this.node("div",(x.done?"✓ ":"")+(x.name||"Niet gepland")));
        const link=this.link(x.recipe_url); if(link) line.append(link);
        card.append(line);
      }
    } else if(this.tab==="freezer") {
      if(!total) card.append(this.node("div","Geen porties op voorraad"));
      for(const x of a.freezer||[]) {
        const line=this.node("div",undefined,"line");
        line.append(this.node("div",x.name+" · "+x.portions+" portie(s)"),this.node("div","Ingevroren "+this.fmt(x.frozen_on,true)+" · richtdatum "+x.quality_date,"small"));
        line.append(this.button("1 portie eruit",()=>this.call("consume_freezer",{batch_id:x.batch_id,portions:1}),false,"full"));
        card.append(line);
      }
    } else {
      const t=a.today;
      const canRegister=Boolean(t.recipe_id)&&t.requires_registration!==false&&!t.done;
      const head=this.node("div",undefined,"row head");
      const summary=this.node("div",undefined,"spacer");
      summary.append(this.node("div",this.fmt(t.date),"small"),this.node("div",t.name||"Niet gepland","title"));
      head.append(this.icon("silverware-fork-knife"),summary); card.append(head);
      if(t.done) {
        card.append(this.node("div","✓ Maaltijd geregistreerd","line"),
          this.node("div","Morgen · "+(a.tomorrow?.name||"Niet gepland"),"small"));
      } else if(canRegister && this.edit) {
        card.append(this.button("← Terug",()=>{this.resetForm();this.error="";this.render();},false,"back"));
        if(t.rating==null) {
          card.append(this.node("div","Beoordeling (optioneel)","small"));
          const stars=this.node("div",undefined,"row stars");
          for(let i=1;i<=5;i++) {
            const selected=i<=(this.rating||0);
            const b=this.button(selected?"★":"☆",()=>{this.rating=i;this.render();},false,selected?"selected":"");
            b.setAttribute("aria-label",i+" sterren");b.setAttribute("aria-pressed",String(selected));stars.append(b);
          }
          card.append(stars);
        }
        const row=this.node("div",undefined,"row");
        row.append(this.node("span","Invriezen"),this.node("span",undefined,"spacer"),
          this.button("−",()=>{this.portions--;this.render();},this.portions===0,"step"),
          this.node("strong",String(this.portions),"count"),
          this.button("+",()=>{this.portions++;this.render();},this.portions>=100,"step"));
        card.append(row,this.button("Opslaan",()=>this.call("finish_meal",{date:t.date,recipe_id:t.recipe_id,rating:t.rating==null?this.rating:null,portions:this.portions}),false,"primary full"));
      } else if(canRegister) {
        if(t.rating) card.append(this.node("div","★ "+t.rating+"/5","small"));
        const link=this.link(t.recipe_url); if(link) card.append(link);
        if(t.ingredients?.length) {
          card.append(this.button(this.details?"Verberg ingrediënten":"Ingrediënten bekijken",()=>{this.details=!this.details;this.render();},false,"full"));
          if(this.details) {
            const ul=this.node("ul",undefined,"ingredients");
            for(const item of t.ingredients) ul.append(this.node("li",item));
            card.append(ul);
          }
        }
        card.append(this.button("Maaltijd registreren",()=>{this.edit=true;this.render();},false,a.after_dinner?"primary full":"full"));
      } else if(t.name) {
        card.append(this.node("div","Morgen · "+(a.tomorrow?.name||"Niet gepland"),"small"));
      }
    }
    this.shadowRoot.replaceChildren(css,card);
  }
}
if(!customElements.get("eetplanning-card")) customElements.define("eetplanning-card",EetplanningCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(x=>x.type==="eetplanning-card")) window.customCards.push({type:"eetplanning-card",name:"Eetplanning",description:"Vandaag, weekmenu en vriezervoorraad"});
