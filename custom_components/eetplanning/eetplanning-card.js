const EETPLANNING_RATING_LABELS = [
  "", "Niet meer maken", "Viel tegen", "Prima voor de afwisseling",
  "Zeker vaker eten", "Absolute favoriet"
];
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
    this.showStock=false;
    this.newItem="";
    this.stockQuery="";
    this.stockCategory="Alle";
  }
  resetForm() { this.rating=null; this.portions=0; this.edit=false; this.details=false; }
  static getStubConfig() { return {entity:"sensor.eetplanning_vandaag",shopping_entity:"todo.eetplanning_boodschappen"}; }
  setConfig(config) {
    this.config={...EetplanningCard.getStubConfig(),...config};
    this._state=this._hass?.states[this.config.entity];
    this._shoppingState=this._hass?.states[this.config.shopping_entity];
    this.shoppingRequest++; this.shoppingItems=null; this.shoppingLoading=false; this.shoppingError="";
    this.resetForm(); this.render();
    if(this.tab==="shopping" && this._hass) this.loadShopping();
  }
  set hass(value) {
    this._hass=value;
    const state=value.states[this.config?.entity];
    const shoppingState=value.states[this.config?.shopping_entity];
    const shoppingChanged=shoppingState!==this._shoppingState;
    this._shoppingState=shoppingState;
    if(shoppingChanged && this.tab==="shopping" && !this.busy) this.loadShopping();
    if(state===this._state) { if(shoppingChanged && this.tab==="shopping") this.render(); return; }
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
  async call(service,payload) {
    if(this.busy) return;
    this.busy=true; this.error=""; this.render();
    try {
      await this._hass.callService("eetplanning",service,{payload});
      if(service==="finish_meal") this.resetForm();
      return true;
    } catch(e) { this.error=e.message||String(e); return false; }
    finally { this.busy=false; this.render(); }
  }
  openTab(tab) {
    this.tab=tab; this.stockEditor=null; this.error=""; this.render();
    if(tab==="shopping") this.loadShopping();
  }
  async loadShopping() {
    if(!this._hass || !this.config) return;
    const request=++this.shoppingRequest;
    const entity=this.config.shopping_entity;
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
      await this._hass.callService("todo",service,data,{entity_id:this.config.shopping_entity});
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
    this.stockEditor={name,quantity:record.quantity??"",unit:record.unit||"verpakking",minimum:record.minimum??1,category:record.category||"Overig"};
    this.render();
  }
  renderStockEditor(card) {
    const e=this.stockEditor;
    card.append(this.node("div",e.name,"title"));
    const field=(label,key,type)=>{
      const row=this.node("label",undefined,"row");
      const input=this.node("input",undefined,"spacer");
      input.type=type;input.value=e[key];input.setAttribute("aria-label",label);
      if(type==="number"){input.min="0";input.max="10000";input.step="1";}
      else input.maxLength=32;
      input.addEventListener("input",()=>{e[key]=input.value;});
      row.append(this.node("span",label),input);card.append(row);
    };
    field("Aantal","quantity","number");field("Eenheid","unit","text");field("Minimum","minimum","number");
    const catRow=this.node("label",undefined,"row");
    const cat=this.node("input",undefined,"spacer");cat.value=e.category;cat.maxLength=60;
    cat.setAttribute("aria-label","Categorie");cat.setAttribute("list","stock-categories");
    cat.addEventListener("input",()=>{e.category=cat.value;});
    const options=this.node("datalist");options.id="stock-categories";
    const categories=new Set(["Droge voorraad","Potten & blikken","Sauzen & kruiden","Dranken","Snacks","Diepvries","Huishouden","Overig",
      ...Object.values(this._state?.attributes?.stock||{}).map(x=>x.category).filter(Boolean)]);
    for(const category of categories){const opt=this.node("option");opt.value=category;options.append(opt);}
    catRow.append(this.node("span","Categorie"),cat,options);card.append(catRow);
    const row=this.node("div",undefined,"row");
    row.append(this.button("Annuleren",()=>{this.stockEditor=null;this.render();}),
      this.button("Opslaan",async()=>{
        const valid=v=>v!==""&&Number.isInteger(Number(v))&&Number(v)>=0&&Number(v)<=10000;
        if((e.quantity!==""&&!valid(e.quantity))||!valid(e.minimum)||!String(e.unit).trim()||!String(e.category).trim()){
          this.error="Vul hele aantallen en een eenheid in";this.render();return;
        }
        const ok=await this.call("set_stock",{name:e.name,quantity:e.quantity===""?null:Number(e.quantity),unit:e.unit,minimum:Number(e.minimum),category:e.category});
        if(ok){this.stockEditor=null;this.render();}
      },false,"primary"));
    card.append(row);
  }
  stockGroups(stock) {
    const groups=new Map();
    for(const [name,raw] of Object.entries(stock||{})){
      const record=typeof raw==="object"&&raw!==null?raw:{quantity:raw==="out"?0:null,unit:"verpakking",minimum:1};
      const category=record.category||"Overig";
      if(!groups.has(category)) groups.set(category,[]);
      groups.get(category).push([name,record]);
    }
    return [...groups].sort(([a],[b])=>a==="Overig"?1:b==="Overig"?-1:a.localeCompare(b,"nl")).map(([category,items])=>[category,items.sort(([a],[b])=>a.localeCompare(b,"nl"))]);
  }
  renderQuickStock(card,a) {
    if(this.stockEditor){this.renderStockEditor(card);return;}
    card.append(this.button("← Vandaag",()=>this.openTab("today"),false,"back"),this.node("div","Iets uit voorraad pakken","title"),
      this.node("div","Tik op −1 om een verpakking af te boeken.","small"));
    const groups=this.stockGroups(a.stock);
    const filters=this.node("div",undefined,"chips");
    for(const name of ["Alle",...groups.map(([c])=>c)]) {
      filters.append(this.button(name,()=>{this.stockCategory=name;this.render();},false,"chip "+(this.stockCategory===name?"primary":"")));
    }
    card.append(filters);
    const search=this.node("input",undefined,"full");search.placeholder="Zoek product…";search.value=this.stockQuery;
    search.setAttribute("aria-label","Zoek voorraadproduct");
    const results=this.node("div");card.append(search,results);
    const update=()=>{
      results.replaceChildren();
      let found=false;
      for(const [category,items] of groups){
        if(this.stockCategory!=="Alle"&&this.stockCategory!==category) continue;
        const matches=items.filter(([name])=>name.toLocaleLowerCase("nl").includes(this.stockQuery.toLocaleLowerCase("nl")));
        if(!matches.length) continue;
        found=true;results.append(this.node("div",category,"shopping-group"));
        for(const [name,record] of matches){
          const q=record.quantity;
          const line=this.node("div",undefined,"line");
          const row=this.node("div",undefined,"row");
          const label=this.node("div",undefined,"spacer");
          label.append(this.node("div",name),this.node("div",q==null?"Nog tellen":q+" · "+record.unit+(q===0?" · op":""),"small"));
          const mealItem=(a.today?.stock_items||[]).find(x=>x.name===name);
          row.append(label,this.button("−1",()=>this.call("adjust_stock",{name,delta:-1}),q==null||q===0,"step"));
          line.append(row);
          if(q==null) line.append(this.button("Voorraad tellen",()=>this.editStock(name,record),false,"full"));
          if(mealItem&&!a.today.done&&!mealItem.recorded) {
            line.append(this.button("Voor maaltijd vandaag",()=>this.call("record_stock_use",{date:a.today.date,recipe_id:a.today.recipe_id,name,mode:"use"}),q==null||q===0,"full"));
            line.append(this.node("div","Gebruik deze knop voor het geplande gerecht, zodat je het niet dubbel afboekt.","small"));
          }
          if(q===0) line.append(this.node("div","Voorraad aanvullen via Boodschappen","small"));
          results.append(line);
        }
      }
      if(!found) results.append(this.node("div","Geen producten gevonden","small"));
    };
    search.addEventListener("input",()=>{this.stockQuery=search.value;update();});update();
  }
  renderShopping(card,a) {
    if(this.stockEditor){this.renderStockEditor(card);return;}
    const header=this.node("div",undefined,"row");
    const count=(this.shoppingItems||[]).filter(x=>x.status!=="completed").length;
    header.append(this.node("div","Boodschappen","title"),this.node("span",undefined,"spacer"),
      this.button("↻",()=>this.loadShopping(),this.shoppingLoading,"step"));
    header.lastChild.setAttribute("aria-label","Boodschappen vernieuwen");
    card.append(header);
    if(this.shoppingError) card.append(this.node("div",this.shoppingError,"warn"));
    if(this.shoppingLoading && this.shoppingItems===null) {card.append(this.node("div","Laden…","small"));return;}
    if(!this.shoppingItems) return;
    card.append(this.node("div",count+" nog te halen","small"));
    const quick=this.node("div",undefined,"chips");
    const favorites=new Set(a.shopping_favorites||[]);
    const categorized=this.stockGroups(a.stock).map(([category,items])=>[category,items.map(([name])=>name).filter(name=>favorites.has(name))]);
    const known=new Set(categorized.flatMap(([,items])=>items));
    const other=[...favorites].filter(name=>!known.has(name));
    if(other.length) categorized.push(["Overige favorieten",other]);
    if(favorites.size) card.append(this.node("div","Snel toevoegen","small"));
    for(const [category,names] of categorized) {
      if(!names.length) continue;
      const chips=this.node("div",undefined,"chips");
      for(const name of names) {
        const listed=this.onList(name);
        chips.append(this.button((listed?"✓ ":"+ ")+name,()=>this.addShopping(name),listed||this.shoppingLoading,"chip"));
      }
      card.append(this.node("div",category,"shopping-group"),chips);
    }
    const inputRow=this.node("div",undefined,"row");
    const input=this.node("input",undefined,"spacer");
    input.placeholder="Ander product…";input.value=this.newItem;input.maxLength=100;
    input.setAttribute("aria-label","Product toevoegen");
    input.addEventListener("input",()=>{this.newItem=input.value;});
    input.addEventListener("keydown",e=>{if(e.key==="Enter") this.addShopping(input.value);});
    inputRow.append(input,this.button("+",()=>this.addShopping(input.value),this.shoppingLoading,"step"));
    card.append(inputRow);
    const groups=new Map();
    for(const item of this.shoppingItems) {
      const group=item.description?.trim()||"Overig";
      if(!groups.has(group)) groups.set(group,[]);
      groups.get(group).push(item);
    }
    for(const [group,items] of groups) {
      card.append(this.node("div",group,"shopping-group"));
      for(const item of items) {
        const done=item.status==="completed";
        const b=this.button("",()=>this.shoppingAction("update_item",{item:item.uid,status:done?"needs_action":"completed"}),!item.uid||this.shoppingLoading,"check-item"+(done?" checked":""));
        b.setAttribute("role","checkbox");b.setAttribute("aria-checked",String(done));
        b.append(this.icon(done?"checkbox-marked":"checkbox-blank-outline"),this.node("span",item.summary||""));
        card.append(b);
      }
    }
    card.append(this.button(this.showStock?"Verberg voorraad":"Voorraad beheren",()=>{this.showStock=!this.showStock;this.render();},false,"full"));
    if(this.showStock) {
      const addRow=this.node("div",undefined,"row");
      const addName=this.node("input",undefined,"spacer");
      addName.placeholder="Nieuw voorraadproduct…";addName.maxLength=100;
      addRow.append(addName,this.button("+",()=>{const name=addName.value.trim();if(name&&!Object.hasOwn(a.stock||{},name)) this.call("set_stock",{name,quantity:null});},false,"step"));
      card.append(addRow);
      for(const [category,items] of this.stockGroups(a.stock)) {
        card.append(this.node("div",category,"shopping-group"));
        for(const [name,record] of items) {
        const q=record.quantity;
        const line=this.node("div",undefined,"line");
        const row=this.node("div",undefined,"row");
        row.append(this.node("span",name,"spacer"),
          this.button("−",()=>this.call("adjust_stock",{name,delta:-1}),q==null||q===0,"step"),
          this.node("strong",q==null?"?":String(q),"count"),
          this.button("+",()=>q==null?this.editStock(name,record):this.call("adjust_stock",{name,delta:1}),q>=10000,"step"));
        line.append(row);
        const info=this.node("div",undefined,"row");
        info.append(this.node("span",q==null?"Nog tellen":(q===0?"Op":q<record.minimum?"Aanvullen":record.unit+" · min. "+record.minimum),"small spacer"),
          this.button("Wijzigen",()=>this.editStock(name,record),false,"back"));
        line.append(info);
        if(q!=null&&q<=record.minimum) line.append(this.button(this.onList(name)?"✓ Op lijst":"+ Boodschappenlijst",()=>this.addShopping(name),this.onList(name)||this.shoppingLoading,"full"));
        card.append(line);
        }
      }
    }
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
      .rating-options{display:flex;flex-direction:column;gap:4px;margin:6px 0}
      .rating-option{display:flex;align-items:center;text-align:left;gap:10px;width:100%;padding:6px 10px;background:var(--secondary-background-color)}
      .rating-option.selected{background:color-mix(in srgb,var(--primary-color) 12%,var(--card-background-color));box-shadow:inset 0 0 0 1px var(--primary-color)}
      .rating-stars{font-size:17px;white-space:nowrap;letter-spacing:1px;color:var(--secondary-text-color)}
      .rating-option.selected .rating-stars,.rating-summary .rating-stars{color:var(--state-icon-active-color,#e4a126)}
      .rating-label{font-size:13px;flex:1;min-width:0;overflow-wrap:anywhere}
      .rating-summary{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:4px 0}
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
      .shopping-group{font-size:12px;color:var(--secondary-text-color);font-weight:600;margin:12px 0 2px;white-space:pre-line}
      .check-item{display:flex;gap:8px;align-items:center;text-align:left;width:100%;background:transparent;border-radius:8px;padding:4px 2px;min-height:44px}
      .check-item ha-icon{flex:none;color:var(--primary-color);--mdc-icon-size:22px}
      .check-item span{overflow-wrap:anywhere}
      .check-item.checked span{text-decoration:line-through;color:var(--secondary-text-color)}
      .freezer-link{display:flex;align-items:center;gap:6px;justify-content:center;color:var(--secondary-text-color);background:transparent;font-size:13px;width:100%;margin-top:5px}
      .freezer-link ha-icon{--mdc-icon-size:18px}
      .chips{display:flex;flex-wrap:wrap;gap:4px;margin:6px 0}
      .chip{font-size:12px}
      input,select{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:8px;min-height:40px;box-sizing:border-box;max-width:100%}
    `;
    const card=this.node("ha-card");
    const a=this._state?.attributes;
    if(!a?.today||this._state.state==="unavailable") {
      card.append(this.node("div","Eetplanning niet beschikbaar"));
      this.shadowRoot.replaceChildren(css,card); return;
    }
    const nav=this.node("div",undefined,"nav");
    const total=(a.freezer||[]).reduce((sum,x)=>sum+x.portions,0);
    for(const [tab,label] of [["today","Vandaag"],["week","Week"],["shopping","Boodschappen"]]) {
      const b=this.button(label,()=>this.openTab(tab),false,this.tab===tab?"active":"");
      b.setAttribute("aria-pressed",String(this.tab===tab)); nav.append(b);
    }
    card.append(nav);
    if(a.expiring?.length) {
      const n=a.expiring.reduce((sum,x)=>sum+x.portions,0);
      card.append(this.button(n+" portie(s) binnenkort op",()=>{this.tab="freezer";this.render();},false,"warn full"));
    }
    if(this.error) card.append(this.node("div",this.error,"warn"));
    if(this.tab==="quickstock") {
      this.renderQuickStock(card,a);
    } else if(this.tab==="shopping") {
      this.renderShopping(card,a);
    } else if(this.tab==="week") {
      for(const x of a.week||[]) {
        const line=this.node("div",undefined,"line");
        line.append(this.node("div",this.fmt(x.date,true),"small"),this.node("div",(x.done?"✓ ":"")+(x.name||"Niet gepland")));
        const rating=this.ratingSummary(x.rating); if(rating) line.append(rating);
        const link=this.link(x.recipe_url); if(link) line.append(link);
        card.append(line);
      }
    } else if(this.tab==="freezer") {
      card.append(this.button("← Vandaag",()=>this.openTab("today"),false,"back"));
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
        const rating=this.ratingSummary(t.rating); if(rating) card.append(rating);
        card.append(this.node("div","✓ Maaltijd geregistreerd","line"),
          this.node("div","Morgen · "+(a.tomorrow?.name||"Niet gepland"),"small"));
      } else if(canRegister && this.edit) {
        card.append(this.button("← Terug",()=>{this.resetForm();this.error="";this.render();},false,"back"));
        if(t.rating==null) {
          card.append(this.node("div","Beoordeling (optioneel)","small"));
          const options=this.node("div",undefined,"rating-options");
          for(let i=1;i<=5;i++) {
            const selected=i===this.rating;
            const b=this.button("",()=>{this.rating=selected?null:i;this.render();},false,"rating-option"+(selected?" selected":""));
            b.setAttribute("aria-label",i+" sterren: "+EETPLANNING_RATING_LABELS[i]);
            b.setAttribute("aria-pressed",String(selected));
            b.append(this.node("span","★".repeat(i)+"☆".repeat(5-i),"rating-stars"),
              this.node("span",EETPLANNING_RATING_LABELS[i],"rating-label"));
            options.append(b);
          }
          card.append(options);
        }
        const row=this.node("div",undefined,"row");
        row.append(this.node("span","Invriezen"),this.node("span",undefined,"spacer"),
          this.button("−",()=>{this.portions--;this.render();},this.portions===0,"step"),
          this.node("strong",String(this.portions),"count"),
          this.button("+",()=>{this.portions++;this.render();},this.portions>=100,"step"));
        card.append(row,this.button("Opslaan",()=>this.call("finish_meal",{date:t.date,recipe_id:t.recipe_id,rating:t.rating==null?this.rating:null,portions:this.portions}),false,"primary full"));
      } else if(canRegister) {
        for(const task of t.prep||[]) {
          const b=this.button("",()=>this.call("set_prep_task",{date:t.date,recipe_id:t.recipe_id,kind:task.kind,item:task.item,done:!task.done}),false,"check-item"+(task.done?" checked":""));
          b.setAttribute("role","checkbox");b.setAttribute("aria-checked",String(task.done));
          b.append(this.icon(task.done?"checkbox-marked":"checkbox-blank-outline"),this.node("span",(task.kind==="thaw_items"?"Uit vriezer: ":"Uit voorraad: ")+task.item));
          card.append(b);
        }
        if(t.stock_items?.length) {
          card.append(this.node("div","Uit voorraad","shopping-group"));
          for(const item of t.stock_items) {
            const line=this.node("div",undefined,"line");
            line.append(this.node("div",item.name),this.node("div",item.quantity==null?"Nog niet geteld":item.quantity+" "+item.unit+" · op voorraad","small"));
            if(item.recorded) line.append(this.node("div","✓ Voorraad bijgewerkt","small"));
            else {
              const row=this.node("div",undefined,"row");
              const record=(mode)=>this.call("record_stock_use",{date:t.date,recipe_id:t.recipe_id,name:item.name,mode});
              row.append(this.button("−1",()=>record("use"),item.quantity==null||item.quantity===0),
                this.button("☐ Op",()=>record("empty"),false));
              line.append(row);
            }
            card.append(line);
          }
        }
        const rating=this.ratingSummary(t.rating); if(rating) card.append(rating);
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
    if(this.tab==="today"&&!this.edit) {
      const freezerLink=this.button("",()=>this.openTab("freezer"),false,"freezer-link");
      freezerLink.append(this.icon("snowflake"),this.node("span","Vriezer · "+total+" portie(s)"));
      const stockLink=this.button("",()=>{this.stockQuery="";this.stockCategory="Alle";this.openTab("quickstock");},false,"freezer-link");
      stockLink.append(this.icon("package-variant-closed"),this.node("span","Iets uit voorraad pakken"));
      card.append(stockLink,freezerLink);
    }
    this.shadowRoot.replaceChildren(css,card);
  }
}
if(!customElements.get("eetplanning-card")) customElements.define("eetplanning-card",EetplanningCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(x=>x.type==="eetplanning-card")) window.customCards.push({type:"eetplanning-card",name:"Eetplanning",description:"Vandaag, weekmenu, boodschappen en vriezervoorraad"});
