(()=>{
  'use strict';
  const root=document.documentElement;
  const theme=document.getElementById('theme');
  const menu=document.getElementById('menu');
  const mobile=document.getElementById('mobile-nav');
  const safeStorage={
    read(k){try{return window.localStorage.getItem(k)}catch(_){return null}},
    write(k,v){try{window.localStorage.setItem(k,v)}catch(_){} }
  };
  if(safeStorage.read('turbine-theme')==='light')root.dataset.theme='light';
  const isLight=()=>root.dataset.theme==='light';
  function updateTheme(){
    if(!theme)return;
    const action=isLight()?'Dark':'Light';
    theme.textContent=isLight()?'◑ Dark mode':'◐ Light mode';
    theme.setAttribute('aria-label',`Switch to ${action.toLowerCase()} mode`);
    theme.setAttribute('title',`Switch to ${action.toLowerCase()} mode`);
    theme.setAttribute('aria-pressed',String(isLight()));
  }
  updateTheme();
  theme?.addEventListener('click',()=>{
    root.dataset.theme=isLight()?'dark':'light';
    safeStorage.write('turbine-theme',root.dataset.theme);
    updateTheme();
  });
  function closeMenu(returnFocus=false){
    if(!mobile||!menu)return;
    mobile.classList.remove('open');
    menu.setAttribute('aria-expanded','false');
    menu.setAttribute('aria-label','Open navigation');
    if(returnFocus)menu.focus();
  }
  menu?.setAttribute('aria-label','Open navigation');
  menu?.addEventListener('click',()=>{
    if(!mobile)return;
    const willOpen=!mobile.classList.contains('open');
    mobile.classList.toggle('open',willOpen);
    menu.setAttribute('aria-expanded',String(willOpen));
    menu.setAttribute('aria-label',willOpen?'Close navigation':'Open navigation');
  });
  mobile?.addEventListener('click',e=>{if(e.target.closest('a'))closeMenu()});
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&mobile?.classList.contains('open'))closeMenu(true);
  });
  document.addEventListener('click',e=>{
    if(mobile?.classList.contains('open')&&!mobile.contains(e.target)&&!menu?.contains(e.target))closeMenu();
  });

  // R5: native product disclosure with dismissal and focus restoration.
  const product=document.querySelector('.r5-product');
  const productSummary=product?.querySelector('summary');
  function closeProduct(focus=false){if(product?.open){product.open=false;if(focus)productSummary?.focus()}}
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&product?.open){e.preventDefault();closeProduct(true)}});
  document.addEventListener('pointerdown',e=>{if(product?.open&&!product.contains(e.target))closeProduct()});
  product?.addEventListener('click',e=>{if(e.target.closest('a'))closeProduct()});
  function syncHeaderMode(){
    if(menu&&getComputedStyle(menu).display==='none')closeMenu();
    if(product&&getComputedStyle(product.closest('.nav')).display==='none')closeProduct();
  }
  window.addEventListener('resize',syncHeaderMode,{passive:true});
  // Reveal an existing deep-linked target within a disclosure, without removing the anchor.
  function revealHash(){
    let id;try{id=decodeURIComponent(window.location.hash.slice(1))}catch(_){return}
    if(!id)return;const target=document.getElementById(id);if(!target)return;
    let el=target.parentElement;let changed=false;
    while(el){if(el.tagName==='DETAILS'&&!el.open){el.open=true;changed=true}el=el.parentElement}
    if(changed)requestAnimationFrame(()=>target.scrollIntoView({block:'start'}));
  }
  window.addEventListener('hashchange',revealHash);revealHash();
  // Keep actual sticky-header height in the anchor/overlay layout contract.
  const header=document.querySelector('.header');
  const headerRow=header?.querySelector('.head-inner');
  if(headerRow&&typeof ResizeObserver==='function'){
    let headerFrame=0;
    function measureHeader(){
      headerFrame=0;
      const height=`${Math.ceil(headerRow.getBoundingClientRect().height+1)}px`;
      if(root.style.getPropertyValue('--header-height')!==height){
        root.style.setProperty('--header-height',height);
      }
      syncHeaderMode();
    }
    // Never mutate layout from within ResizeObserver delivery.
    function scheduleHeader(){if(!headerFrame)headerFrame=requestAnimationFrame(measureHeader)}
    const headerObserver=new ResizeObserver(scheduleHeader);
    headerObserver.observe(headerRow);
    if(menu)headerObserver.observe(menu);
    scheduleHeader();
  }

  // Page-chapter navigation: desktop remains visible; small layouts collapse.
  const chapterNav=document.querySelector('[data-chapters]');
  if(chapterNav){
    const toggle=chapterNav.querySelector('.chapter-toggle');
    const links=chapterNav.querySelector('.chapter-links');
    let wasCompact=null;
    function chapterViewport(){
      const compact=window.matchMedia('(max-width:1120px)').matches;
      if(compact!==wasCompact){
        links.hidden=compact;
        toggle?.setAttribute('aria-expanded',String(!compact));
        wasCompact=compact;
      }
    }
    chapterViewport();
    window.addEventListener('resize',chapterViewport,{passive:true});
    toggle?.addEventListener('click',()=>{
      links.hidden=!links.hidden;
      toggle.setAttribute('aria-expanded',String(!links.hidden));
      if(!links.hidden)revealCurrentChapter();
    });
    // R30: do not strand keyboard focus inside the collapsed chapter list.
    links.addEventListener('click',e=>{
      const link=e.target.closest('a[href^="#"]');
      if(!link||e.defaultPrevented||e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||!window.matchMedia('(max-width:1120px)').matches)return;
      const target=document.getElementById(link.hash.slice(1));
      if(!target)return;
      links.hidden=true;toggle?.setAttribute('aria-expanded','false');
      if(!target.hasAttribute('tabindex')){
        target.setAttribute('tabindex','-1');
        target.addEventListener('blur',()=>target.removeAttribute('tabindex'),{once:true});
      }
      target.focus({preventScroll:true});
      // Keep the native fragment navigation and history behaviour.
    });
    chapterNav.addEventListener('keydown',e=>{
      if(e.key==='Escape'&&!links.hidden&&window.matchMedia('(max-width:1120px)').matches){
        e.preventDefault();links.hidden=true;toggle?.setAttribute('aria-expanded','false');toggle?.focus();
      }
    });
    const chapterLinks=[...links.querySelectorAll('a[href^="#"]')];
    const sections=chapterLinks.map(a=>document.getElementById(a.hash.slice(1)));
    // R27: enhance only the existing chapter navigation, without altering links.
    let chapterPositionCount=null, chapterPositionFill=null;
    let chapterPulse=null, chapterPulseAnimation=null, chapterActiveIndex=-1;
    const chapterGroups=[...links.querySelectorAll('.chapter-group-label')];
    const chapterGroupByLink=new Map();
    let chapterGroup=null;
    for(const child of links.children){
      if(child.matches('.chapter-group-label'))chapterGroup=child;
      else if(child.matches('a[href^="#"]'))chapterGroupByLink.set(child,chapterGroup);
    }
    if(chapterNav.matches('nav.aside[data-chapters]')&&chapterLinks.length){
      chapterNav.classList.add('chapter-neural');
      chapterNav.classList.toggle('chapter-long',chapterLinks.length>=10);
      chapterPulse=document.createElement('span');
      chapterPulse.className='chapter-pulse';
      chapterPulse.setAttribute('aria-hidden','true');
      links.append(chapterPulse);
      // Use chapter-specific glyphs only for the six known Difference-page links.
      const differenceHashes=['#section-1','#section-2','#section-3','#section-4','#section-5','#growth-first'];
      const differenceGlyphs=[
        'M12 3 3 8l9 5 9-5-9-5ZM3 12l9 5 9-5M3 16l9 5 9-5',
        'M12 12c-2-3-3.5-5-6-5a5 5 0 0 0 0 10c2.5 0 4-2 6-5s3.5-5 6-5a5 5 0 0 1 0 10c-2.5 0-4-2-6-5Z',
        'm13 2-9 12h7l-1 8 10-12h-7l1-8Z',
        'M6 3v4m12-4v4M4 10h16M4 5h16v16H4zM8 15l3 3 5-5',
        'M4 20v-5m5 5v-8m5 8V9m5 11V5M4 10l6-3 4 1 6-5m-5 0h5v5',
        'M12 8v4m-6 5 6-5 6 5M12 8a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM6 22a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm12 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z'
      ];
      if(chapterLinks.length===differenceHashes.length&&chapterLinks.every((a,i)=>a.hash===differenceHashes[i])){
        chapterLinks.forEach((a,i)=>{
          const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
          svg.setAttribute('class','chapter-glyph');
          svg.setAttribute('viewBox','0 0 24 24');
          svg.setAttribute('aria-hidden','true');
          svg.setAttribute('focusable','false');
          const path=document.createElementNS('http://www.w3.org/2000/svg','path');
          path.setAttribute('d',differenceGlyphs[i]);
          path.setAttribute('fill','none');
          path.setAttribute('stroke','currentColor');
          path.setAttribute('stroke-width','1.6');
          path.setAttribute('stroke-linecap','round');
          path.setAttribute('stroke-linejoin','round');
          svg.append(path);
          a.prepend(svg);
          a.classList.add('has-chapter-glyph');
        });
      }
      const position=document.createElement('div');
      position.className='chapter-position';
      // Decorative position indicator; aria-current remains the accessible source.
      position.setAttribute('aria-hidden','true');
      const label=document.createElement('div');
      label.className='chapter-position-label';
      const labelText=document.createElement('span');
      labelText.textContent='SECTION';
      chapterPositionCount=document.createElement('span');
      chapterPositionCount.className='chapter-position-count';
      label.append(labelText,chapterPositionCount);
      const track=document.createElement('div');
      track.className='chapter-position-track';
      chapterPositionFill=document.createElement('span');
      chapterPositionFill.className='chapter-position-fill';
      track.append(chapterPositionFill);
      position.append(label,track);
      links.after(position);
    }
    function updateChapterPosition(index){
      if(!chapterPositionCount||!chapterPositionFill)return;
      const total=chapterLinks.length;
      const format=value=>String(value).padStart(2,'0');
      const label=format(index+1)+' / '+format(total);
      if(chapterPositionCount.textContent!==label){
        chapterPositionCount.textContent=label;
        chapterPositionFill.style.setProperty('--chapter-position',String((index+1)/total));
      }
    }
    // R28: keep focus visible and animate only genuine changes of section.
    function revealCurrentChapter(){
      const selected=chapterLinks[chapterActiveIndex];
      if(!selected||links.hidden||!links.clientHeight)return;
      const focused=document.activeElement;
      if(focused&&links.contains(focused)&&focused!==selected)return;
      const lr=links.getBoundingClientRect(), ar=selected.getBoundingClientRect();
      const clearance=8;
      if(ar.height+2*clearance>links.clientHeight||ar.top<lr.top+clearance){
        links.scrollTop+=ar.top-lr.top-clearance;
      }else if(ar.bottom>lr.bottom-clearance){
        links.scrollTop+=ar.bottom-lr.bottom+clearance;
      }
    }
    function runChapterPulse(previous,selected){
      if(chapterPulseAnimation){chapterPulseAnimation.cancel();chapterPulseAnimation=null}
      if(!chapterPulse||!previous||!selected||links.hidden||!links.clientHeight||
         typeof chapterPulse.animate!=='function'||
         window.matchMedia('(prefers-reduced-motion: reduce), (forced-colors: active)').matches)return;
      const lr=links.getBoundingClientRect();
      const scrollTop=links.scrollTop;
      const midpoint=element=>{
        const r=element.getBoundingClientRect();
        return scrollTop+r.top-lr.top+r.height/2;
      };
      const target=midpoint(selected);
      if(target<scrollTop||target>scrollTop+links.clientHeight)return;
      const maxTop=Math.max(0,links.scrollHeight-22);
      const clamp=(value,min,max)=>Math.min(max,Math.max(min,value));
      const start=clamp(clamp(midpoint(previous),scrollTop,scrollTop+links.clientHeight)-11,0,maxTop);
      const end=clamp(target-11,0,maxTop);
      if(Math.abs(start-end)<2)return;
      const translate=value=>'translateY('+value+'px)';
      chapterPulseAnimation=chapterPulse.animate([
        {transform:translate(start),opacity:0},
        {transform:translate(start),opacity:.8,offset:.12},
        {transform:translate(end),opacity:1,offset:.78},
        {transform:translate(end),opacity:0}
      ],{duration:420,easing:'cubic-bezier(.2,.7,.3,1)'});
    }
    function applyChapterState(index,reveal=false){
      const selected=chapterLinks[index];
      if(!selected)return;
      const previousIndex=chapterActiveIndex;
      const changed=index!==previousIndex;
      if(changed){
        chapterLinks.forEach((a,i)=>{
          if(i===index)a.setAttribute('aria-current','location');
          else a.removeAttribute('aria-current');
          a.classList.toggle('chapter-before-current',i<index);
        });
        const activeGroup=chapterGroupByLink.get(selected);
        chapterGroups.forEach(group=>group.classList.toggle('chapter-group-active',group===activeGroup));
        chapterActiveIndex=index;
        updateChapterPosition(index);
      }
      if((changed&&!wasCompact)||reveal)revealCurrentChapter();
      if(changed&&previousIndex>=0)runChapterPulse(chapterLinks[previousIndex],selected);
    }
    let revealAfterResize=false;
    let scheduled=false;
    function updateCurrentChapter(){
      scheduled=false;
      const header=document.querySelector('.header');
      const base=(header?.getBoundingClientRect().height||82)+55;
      const pad=parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop)||0;
      const margin=sections[0]?(parseFloat(getComputedStyle(sections[0]).scrollMarginTop)||0):0;
      const offset=Math.max(base,pad+margin+12);
      let current=0;
      for(let i=0;i<sections.length;i++){
        const element=sections[i];
        if(element&&element.getBoundingClientRect().top<=offset)current=i;
      }
      applyChapterState(current,revealAfterResize);
      revealAfterResize=false;
    }
    const scheduleChapter=()=>{
      if(!scheduled){scheduled=true;window.requestAnimationFrame(updateCurrentChapter)}
    };
    chapterLinks.forEach((a,i)=>a.addEventListener('click',()=>{
      applyChapterState(i);
      window.setTimeout(scheduleChapter,300);
    }));
    window.addEventListener('scroll',scheduleChapter,{passive:true});
    window.addEventListener('resize',()=>{revealAfterResize=true;scheduleChapter()},{passive:true});
    window.addEventListener('hashchange',scheduleChapter);
    updateCurrentChapter();
  }

  // R8: keep the floating trial link clear of focused controls and the last page content.
  const trialLaunch=document.querySelector('.trial-launch');
  if(trialLaunch){
    let trialFrame=0;
    function measureTrial(){
      trialFrame=0;
      const fixed=getComputedStyle(trialLaunch).position==='fixed';
      const rect=trialLaunch.getBoundingClientRect();
      const inset=fixed?Math.max(0,window.innerHeight-rect.bottom):0;
      const clearance=`${Math.ceil(rect.height+inset+22)}px`;
      if(root.style.getPropertyValue('--trial-clearance')!==clearance){
        root.style.setProperty('--trial-clearance',clearance);
      }
      const focus=document.activeElement;
      const box=focus?.getBoundingClientRect();
      const overlaps=Boolean(fixed&&focus&&focus!==document.body&&focus!==root&&focus!==trialLaunch&&box&&box.width&&box.height&&box.left<rect.right+6&&box.right>rect.left-6&&box.top<rect.bottom+6&&box.bottom>rect.top-6);
      trialLaunch.toggleAttribute('data-focus-overlap',overlaps);
    }
    function scheduleTrial(){if(!trialFrame)trialFrame=requestAnimationFrame(measureTrial)}
    measureTrial();
    if(typeof ResizeObserver==='function')new ResizeObserver(scheduleTrial).observe(trialLaunch);
    window.addEventListener('resize',scheduleTrial,{passive:true});
    window.addEventListener('scroll',scheduleTrial,{passive:true});
    document.addEventListener('focusin',measureTrial);
    document.addEventListener('focusout',scheduleTrial);
  }

  // WEB-01 preview boundary: no network, mailto or tenant action is authorised.
  const form=document.querySelector('#enquiry');
  const status=document.querySelector('#form-status');
  const setStatus=(message)=>{if(status){status.textContent=message;status.classList.add('status-notice')}};
  if(form){
    const purpose=form.dataset.enquiryPurpose==='trial-interest'?'trial-interest':'general';
    setStatus(purpose==='trial-interest'?'Preview only: use sample details. No account, enquiry or trial is created.':'Preview only: no enquiry service is connected. Your information stays in this browser.');
    form.addEventListener('submit',e=>{
      e.preventDefault();
      const required=[...form.querySelectorAll('[required]')];
      for(const input of required){
        if(typeof input.value==='string')input.value=input.value.trim();
      }
      if(!form.reportValidity()){
        setStatus(purpose==='trial-interest'?'Please complete the three required trial details. Nothing has been sent.':'Please complete the required fields to check your enquiry. Nothing has been sent.');
        return;
      }
      const message=purpose==='trial-interest'
        ? 'Your trial details pass the local checks. Activation is not yet available. No information was sent and no account or trial was created.'
        : 'Your enquiry details pass the local form checks. This preview cannot send the request or initiate a trial.';
      setStatus(message);
      window.TURBINE_Telemetry?.emit('contact_attempt_blocked');
    });
  }


  // R10: local, illustrative cost comparison. No storage or network side effects.
  const startupContext=document.getElementById('startup-trial-context');
  if(startupContext && new URLSearchParams(location.search).get('segment')==='startup') startupContext.hidden=false;
  const calculator=document.querySelector('[data-savings]');
  if(calculator){
    const inputs=[...calculator.querySelectorAll('input[type=number]')];
    const retired=[...calculator.querySelectorAll('[data-retired-cost]')];
    const find=id=>document.getElementById(id);
    const out=calculator.querySelector('.savings-result');
    const currency=new Intl.NumberFormat('en-ZA',{style:'currency',currency:'ZAR',minimumFractionDigits:2,maximumFractionDigits:2});
    const fmt=cents=>currency.format(cents/100);
    const money=input=>Math.round(Number(input.value)*100);
    const resultIds=['savings-current','savings-new','savings-monthly','savings-annual','savings-first-year','savings-percent'];
    function calculate(){
      let valid=true;
      for(const input of inputs){
        const n=Number(input.value);
        const ok=input.value.trim()!==''&&Number.isFinite(n)&&n>=0&&n<=100000000&&input.validity.valid;
        if(ok)input.removeAttribute('aria-invalid');
        else{input.setAttribute('aria-invalid','true');valid=false;}
      }
      if(!valid){
        for(const id of resultIds)find(id).textContent='—';
        find('savings-validation').textContent='Enter an amount from R0 to R100,000,000 in every field, using up to two decimal places.';
        find('savings-current-bar').style.width='0%';find('savings-new-bar').style.width='0%';
        delete out.dataset.negative;return;
      }
      const current=retired.reduce((sum,input)=>sum+money(input),0);
      const next=money(find('cost-turbine'))+money(find('cost-extra'));
      const monthly=current-next,annual=monthly*12,firstYear=annual-money(find('cost-migration'));
      const values=[current,next,monthly,annual,firstYear];
      resultIds.slice(0,5).forEach((id,i)=>find(id).textContent=fmt(values[i]));
      find('savings-percent').textContent=current===0?'No retired subscription baseline; percentage not applicable.':`${Math.abs(monthly/current*100).toFixed(1)}% recurring cost ${monthly<0?'increase':'reduction'}`;
      const scale=Math.max(current,next,1);
      find('savings-current-bar').style.width=`${current/scale*100}%`;
      find('savings-new-bar').style.width=`${next/scale*100}%`;
      out.dataset.negative=String(monthly<0||firstYear<0);
      find('savings-validation').textContent=monthly<0?'In this scenario, recurring costs increase.':firstYear<0?'Recurring savings do not cover the first-year migration cost.':'Comparison updated using your figures.';
    }
    document.querySelectorAll('[data-price-amount]').forEach(link=>link.addEventListener('click',()=>{
      const value=link.dataset.priceAmount;
      if(['499','599','999','2499','4999'].includes(value)){find('cost-turbine').value=value;calculate();}
    }));
    calculator.addEventListener('input',calculate);
    find('savings-reset').addEventListener('click',()=>{for(const input of inputs)input.value=input.defaultValue;calculate();});
    calculate();
  }

})();
