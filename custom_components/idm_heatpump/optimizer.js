// Admin-only data is loaded through the authenticated Home Assistant client.
class IdmSmartOptimizer extends HTMLElement {
  set hass(value) {
    this.client = value;
    if (this.menu) this.menu.hass = value;
    if (this.isConnected && !this.timer) this.start();
  }
  connectedCallback() { if (this.client && !this.timer) this.start(); }
  disconnectedCallback() { clearInterval(this.timer); this.timer = null; }
  start() {
    this.timer = setInterval(() => this.load(), 60000);
    this.load();
  }
  async load() {
    const de = this.client.language.startsWith("de");
    const tr = (a,b) => de ? a : b;
    const root = this.shadowRoot || this.attachShadow({mode:"open"});
    let systems;
    try { systems = await this.client.callApi("GET","idm_heatpump/optimizer"); }
    catch { this.last=null; root.textContent = tr("Verlauf nicht erreichbar","History unavailable"); return; }
    if (!this.isConnected) return;
    if (this.last === JSON.stringify([systems,de])) return;
    this.last = JSON.stringify([systems,de]);
    root.innerHTML = `<style>
      :host{display:block;height:100%;overflow:auto;color:var(--primary-text-color);background:var(--primary-background-color)}
      header{display:flex;align-items:center;gap:12px;padding:8px 14px;background:var(--app-header-background-color);color:var(--app-header-text-color);font-size:19px}
      main{max-width:980px;margin:auto;padding:16px}article,details{background:var(--card-background-color);padding:16px;border-radius:14px;margin:10px 0}
      b{font-size:20px}p{line-height:1.55}small{color:var(--secondary-text-color);font-size:14px}summary{cursor:pointer;line-height:1.6}
      section{display:flex;gap:4px;align-items:end;height:68px;margin-top:16px}i{flex:1;background:var(--primary-color);border-radius:4px 4px 0 0}
      div{border-top:1px solid var(--divider-color);padding:10px 0;line-height:1.6}
    </style><header><ha-menu-button></ha-menu-button> iDM Smart Energy Optimizer</header><main></main>`;
    this.menu=root.querySelector("ha-menu-button"); this.menu.hass=this.client;
    const main=root.querySelector("main");
    const put=(parent,tag,text)=>{const el=document.createElement(tag);el.textContent=text;parent.append(el);return el};
    const fmt=(at,timeStyle="short")=>new Date(at).toLocaleString(de?"de-DE":"en-GB",{dateStyle:"short",timeStyle,timeZone:this.client.config.time_zone});
    const day=t=>new Date(t*1000).toLocaleDateString(de?"de-DE":"en-GB",{timeZone:this.client.config.time_zone});
    const reason=de?{limit:"Leistungsgrenze, EVU-Sperre oder Freigabe unklar",fault:"Störung",missing:"Messwerte fehlen",heater:"Heizstab aktiv",runtime:"Kurze Verdichterlaufzeit",battery:"Entladung oder Ladestand unter 30 %",window:"Auf günstigeres Zeitfenster warten",surplus:"PV-Überschuss verfügbar",legacy:"Importierte Prognose",unavailable:"Prognose fehlt"}:
      {limit:"Limit, utility lock or unknown status",fault:"Fault",missing:"Incomplete data",heater:"Heater active",runtime:"Short compressor runtime",battery:"Discharging or below 30%",window:"Wait for a better window",surplus:"PV surplus available",legacy:"Imported forecast",unavailable:"Forecast unavailable"};
    const labels=de?{pv:"PV",battery:"Entladung",soc:"Akku",thor:"AC THOR",heater:"Heizstab",export:"Einspeisung",runtime:"Laufzeit",fault:"Störung",dhw_gap:"Abstand Warmwassersoll",dhw:"Warmwasser"}:{dhw_gap:"Hot water gap"};
    put(main,"p",tr("Experiment · Nur Beobachtung. Prognosen können falsch liegen. Der Optimierer ändert keine Sollwerte. Andere Automationen laufen unabhängig.","Experimental · Observation only. Forecasts may be wrong. The optimizer never changes targets. Other automations run independently."));
    for (const {title,rows,entry_id} of systems) {
      put(main,"h2",title);
      const label=put(main,"label",tr("Bridge-Verlauf importieren ","Import bridge history "));
      const file=put(label,"input","");file.type="file";file.accept=".json";
      file.onchange=async()=>{
        if(!file.files.length||!confirm(tr("Alte Prognosen für diese Anlage übernehmen? ","Import old forecasts for this system? ")+title))return;
        try {
          if(file.files[0].size>2000000) throw Error();
          const records=JSON.parse(await file.files[0].text());
          const result=await this.client.callApi("POST","idm_heatpump/optimizer",{entry_id,records});
          await this.load();
          alert(tr("Übernommene Einträge ","Imported records ")+result.added);
        } catch {alert(tr("Import fehlgeschlagen","Import failed"))}
      };
      const groups=new Map();
      for(const row of rows.slice().reverse()){
        const date=day(row.observed);
        if(!groups.has(date)) groups.set(date,[]);
        groups.get(date).push(row);
      }
      const last=rows.at(-1),card=put(main,"article","");
      put(card,"b",tr(`${rows.length} Einträge · 0 Steuereingriffe`,`${rows.length} records · 0 control actions`));
      put(card,"p",tr("Letzte 14 Tage · Einträge je Tag, neuester rechts","Last 14 days · Records per day, newest on right"));
      const graph=put(card,"section","");
      for(const [d,items] of [...groups].reverse()){
        const bar=put(graph,"i","");bar.style.height=Math.min(100,4+items.length)+"%";bar.title=d+" · "+items.length;
      }
      if(!last) continue;
      const describe=r=>[fmt(r.observed*1000),reason[r.reason],r.dhw?tr("Warmwasser möglich","Hot water opportunity"):"",r.window&&["window","surplus"].includes(r.reason)?tr("Heizfenster ","Heating window ")+fmt(r.window):""].filter(Boolean).join(" · ");
      put(card,"p",describe(last));
      put(card,"small",tr("Gelernte Tagesstunden ","Learned hours ")+(last.learned||0)+"/24");
      for(const [d,items] of groups){
        const detail=put(main,"details","");
        put(detail,"summary",d+" · "+items.length+tr(" Einträge · Warmwasserchancen "," records · hot water opportunities ")+items.filter(r=>r.dhw).length);
        for(const row of items){
          const line=put(detail,"div",describe(row));
          const parts=Object.entries(row.readings||{}).map(([k,v])=>(labels[k]||k)+" "+(typeof v==="boolean"?(v?tr("ja","yes"):tr("nein","no")):v+({soc:"%",runtime:" min",dhw_gap:" °C"}[k]||" W")));
          if(row.limit_kw!=null) parts.push("4108 · "+(row.limit_kw===-1?tr("frei","free"):row.limit_kw+" kW"));
          if(row.utility_free===false) parts.push(tr("EVU gesperrt oder unbekannt","Utility locked or unknown"));
          if(row.watts!=null) parts.unshift(tr("Wärmepumpe ","Heat pump ")+row.watts+" W");
          if(row.missing?.length) parts.push(tr("Fehlt ","Missing ")+row.missing.map(k=>labels[k]||k).join(", "));
          if(row.window) parts.push(tr("Modellfenster ","Model window ")+fmt(row.window));
          if(row.temperature!=null) parts.push(row.temperature+" °C");
          if(row.cloud!=null) parts.push(row.cloud+tr("% Wolken","% clouds"));
          if(row.price!=null) parts.push(row.price+" €/kWh");
          if(row.solar!=null) parts.push("PV "+row.solar+" W");
          line.append(document.createElement("br"));put(line,"small",parts.join(" · "));
        }
      }
    }
  }
}
if(!customElements.get("idm-smart-optimizer")) customElements.define("idm-smart-optimizer",IdmSmartOptimizer);
