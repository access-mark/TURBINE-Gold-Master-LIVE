/* TURBINE WEB-01 R20 | Preview-only local instrumentation.
   Fixed event schemas, no free text, credentials, search terms or form contents.
   Network adapters are deliberately disabled until a separately approved release. */
(()=>{
  'use strict';
  const events=[];
  const paths=new Set(["404.html","about.html","accessibility.html","adoption.html","assets-and-field-service.html","business-foundation.html","business-intelligence.html","business-types.html","capabilities.html","command.html","commerce-and-orders.html","commercial-adoption.html","contact.html","customer-communications.html","customer-service.html","digital-advertising.html","documents-and-approvals.html","enterprise.html","experience.html","faq.html","finance-and-banking.html","founding-500.html","getting-started.html","guide.html","index.html","industries.html","industry-01.html","industry-02.html","industry-03.html","industry-04.html","industry-05.html","industry-06.html","industry-07.html","industry-08.html","industry-09.html","industry-10.html","industry-11.html","industry-12.html","industry-13.html","industry-14.html","industry-15.html","industry-16.html","integrations.html","journeys.html","manufacturing.html","marketing-automation.html","marketing-intelligence.html","marketing.html","migration.html","my-business.html","occupation.html","occupations.html","platform.html","pricing.html","privacy.html","procurement-and-inventory.html","product-stack.html","projects-and-delivery.html","roles/accountant.html","roles/architect.html","roles/bookkeeper.html","roles/business-consultant.html","roles/car-mechanic.html","roles/chief-executive-officer.html","roles/cleaning-company-owner.html","roles/commercial-farmer.html","roles/construction-company-owner.html","roles/dentist-practice-owner.html","roles/electrician.html","roles/estate-agent.html","roles/garden-services-business-owner.html","roles/gardener.html","roles/hair-salon-owner.html","roles/logistics-company-owner.html","roles/managed-service-provider-owner.html","roles/manufacturing-business-owner.html","roles/marketing-agency-owner.html","roles/mining-services-owner.html","roles/nonprofit-director.html","roles/plumber.html","roles/property-manager.html","roles/qse-finance-manager.html","roles/qse-owner.html","roles/real-estate-agency-owner.html","roles/restaurant-owner.html","roles/retail-store-owner.html","roles/school-principal.html","sales-and-crm.html","search-and-seo.html","security.html","social-marketing.html","solutions.html","startups.html","terms.html","trial.html","website-studio.html","why-turbine.html","workflow-and-automation.html","workforce.html"]);
  const stages=new Set(['starting','startup','solo','team','growing','enterprise','micro','sme','qse','medium','all']);
  const groups=new Set(["all","professional-services","it-and-managed-services","manufacturing-and-production","retail-wholesale-and-distribution","construction-and-contracting","healthcare-and-wellness-administration","mining-and-industrial-services","property-and-real-estate","education-training-and-skills","marketing-media-and-creative-work","logistics-and-field-services","hospitality-food-and-accommodation","agriculture-farming-and-agribusiness","repairs-installations-and-maintenance","one-person-and-independent-businesses","nonprofits-and-community-organisations","leadership-management-and-enterprise","public-and-community-services"]);
  const focuses=new Set(['stock','service','setup','scale','growth','customers','work','money','people']);
  const destinationEvents=new Set(['navigation_click','trial_cta_click','occupation_profile_open']);
  const emptyEvents=new Set(['page_view','website_guide_open','website_guide_close','contact_attempt_blocked','scroll_depth_75']);
  const safePath=raw=>{
    if(typeof raw!=='string')return null;
    if(paths.has(raw))return raw;
    let pathname;
    try{const url=new URL(raw,window.location.href);if(!['http:','https:'].includes(url.protocol)||url.origin!==window.location.origin)return null;pathname=url.pathname;}catch(_){return null}
    const parts=pathname.split('/').filter(Boolean);
    if(parts.length===0)return 'index.html';
    const tail=parts.slice(-2).join('/');
    if(paths.has(tail))return tail;
    const last=parts.at(-1);
    return paths.has(last)?last:null;
  };
  const page=()=>safePath(window.location.href)||'404.html';
  const boundedInt=(value,min,max)=>Number.isInteger(value)&&value>=min&&value<=max;
  function emit(name,detail={}){
    if(typeof name!=='string'||!detail||typeof detail!=='object')return false;
    let payload={};
    if(emptyEvents.has(name)){}
    else if(destinationEvents.has(name)){
      const dest=safePath(detail.destination);if(!dest)return false;
      payload={destination:dest};
    }else if(name==='chapter_jump'){
      const dest=detail.destination;
      if(typeof dest!=='string'||dest.length>65||!document.getElementById(dest))return false;
      payload={destination:dest};
    }else if(name==='business_stage_select'){
      if(!stages.has(detail.stage))return false;payload={stage:detail.stage};
    }else if(name==='business_focus_select'){
      if(!focuses.has(detail.focus))return false;payload={focus:detail.focus};
    }else if(name==='occupation_search'){
      const {query_length,results_count,category,stage}=detail;
      if(!boundedInt(query_length,0,100)||!boundedInt(results_count,0,100000)||!groups.has(category)||!stages.has(stage))return false;
      payload={query_length,results_count,category,stage};
    }else return false;
    const record=Object.freeze({event:name,page:page(),...payload});
    events.push(record);if(events.length>60)events.shift();
    document.dispatchEvent(new CustomEvent('turbine:analytics',{detail:record}));
    return true;
  }
  window.TURBINE_Telemetry=Object.freeze({
    emit,
    connectWithConsent(){return false;}, // Preview cannot connect any forwarding adapter.
    disconnect(){},
    inspect(){return events.map(e=>({...e}));}
  });
  document.addEventListener('DOMContentLoaded',()=>{
    emit('page_view');let depthRecorded=false;
    window.addEventListener('scroll',()=>{
      if(depthRecorded)return;
      const maximum=Math.max(1,document.documentElement.scrollHeight-window.innerHeight);
      if(window.scrollY/maximum>=.75){depthRecorded=true;emit('scroll_depth_75');}
    },{passive:true});
    document.addEventListener('click',e=>{
      const a=e.target.closest('a[href]');if(!a)return;
      const href=a.getAttribute('href')||'';
      if(href.startsWith('#')){try{emit('chapter_jump',{destination:decodeURIComponent(href.slice(1))});}catch(_){}return;}
      const destination=safePath(href);if(!destination)return;
      // Store only known local destination names, never query strings or external URLs.
      if(destination==='trial.html')emit('trial_cta_click',{destination});
      if(destination==='occupation.html'||destination==='occupations.html'||destination.startsWith('roles/'))emit('occupation_profile_open',{destination});
      if(a.closest('.nav,.mobile-nav'))emit('navigation_click',{destination});
    });
  });
})();
