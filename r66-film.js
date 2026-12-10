(()=>{
  'use strict';
  const launch=document.getElementById('r66-film-launch');
  const panel=document.getElementById('r66-film');
  if(!launch||!panel)return;
  const close=panel.querySelector('[data-r66-close]');
  const poster=panel.querySelector('[data-r66-play]');
  const image=poster.querySelector('img');
  const screen=panel.querySelector('.r66-film__screen');
  const end=panel.querySelector('.r66-film__end');
  const replay=panel.querySelector('[data-r66-replay]');
  const status=panel.querySelector('.r66-film__status');
  const fallback=panel.querySelector('.r66-film__fallback');
  const stage=panel.closest('.f500-exec-stage');
  const wide=matchMedia('(min-width:1100px) and (min-height:640px)');
  const reduce=matchMedia('(prefers-reduced-motion: reduce)');
  const sessionKey='turbine.r66.p2.film.welcome';
  let video=null, dismissed=false;
  function sessionSeen(){if(dismissed)return true;try{return sessionStorage.getItem(sessionKey)==='1'}catch{return false}}
  function remember(){dismissed=true;try{sessionStorage.setItem(sessionKey,'1')}catch{}}
  function clearVideo(){if(!video)return;const old=video;video=null;old.pause();old.removeAttribute('src');old.load();old.remove()}
  function reset(){clearVideo();poster.hidden=false;end.hidden=true;status.hidden=true;status.textContent='';fallback.hidden=true}
  function dock(){
    panel.classList.remove('r66-film--docked');
    if(!wide.matches||!stage)return false;
    const r=stage.getBoundingClientRect();
    const header=document.querySelector('.header')?.getBoundingClientRect();
    const usable=Math.min(r.height,innerHeight-r.top-16);
    const w=Math.floor(Math.min(272,innerWidth*.20,r.width*.55,(usable-122)*9/16+26));
    if(w<178||r.width<330||r.top<(header?.bottom||0)+4)return false;
    panel.style.setProperty('--r66-dock-width',w+'px');panel.classList.add('r66-film--docked');return true;
  }
  function show(manual=false){
    if(!panel.hidden)return;
    reset();dock();if(!image.getAttribute('src'))image.src=image.dataset.src;
    panel.hidden=false;launch.setAttribute('aria-expanded','true');remember();
    if(manual){poster.focus({preventScroll:true});if(!panel.classList.contains('r66-film--docked'))panel.scrollIntoView({block:'nearest',behavior:'instant'})}
  }
  function hide(restore=false){if(panel.hidden)return;const hadFocus=panel.contains(document.activeElement);panel.hidden=true;reset();launch.setAttribute('aria-expanded','false');remember();if(restore||hadFocus)launch.focus({preventScroll:true})}
  function message(t){status.textContent=t;status.hidden=false}
  function play(){
    clearVideo();end.hidden=true;poster.hidden=true;fallback.hidden=true;status.hidden=true;
    const el=document.createElement('video');video=el;
    el.controls=true;el.playsInline=true;el.muted=true;el.preload='none';el.setAttribute('aria-label','TURBINE promotional film');el.poster=image.dataset.src;
    el.addEventListener('ended',()=>{if(video!==el)return;clearVideo();end.hidden=false;status.hidden=true;if(panel.contains(document.activeElement)||document.activeElement===document.body)end.querySelector('a').focus({preventScroll:true})});
    el.addEventListener('error',()=>{if(video!==el)return;clearVideo();poster.hidden=false;message('Video could not load. Try again or open the video directly.');fallback.hidden=false;poster.focus({preventScroll:true})});
    screen.insertBefore(el,end);el.src=panel.dataset.video;el.focus({preventScroll:true});
    const attempt=el.play();if(attempt)attempt.catch(()=>{if(video===el)message('Press play in the video controls to start. Sound is off until you enable it.')});
  }
  // Static href remains a working media link even when this enhancement fails to load.
  launch.setAttribute('role','button');
  launch.setAttribute('aria-controls','r66-film');
  launch.setAttribute('aria-expanded','false');
  launch.addEventListener('click',e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();panel.hidden?show(true):hide(true)});
  launch.addEventListener('keydown',e=>{if(e.key===' '){e.preventDefault();launch.click()}});
  close.addEventListener('click',()=>hide(true));poster.addEventListener('click',play);replay.addEventListener('click',play);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden)hide(panel.contains(document.activeElement))});
  for(const id of ['website-guide-trigger','menu'])document.getElementById(id)?.addEventListener('click',()=>hide(false));
  document.querySelector('.r5-product')?.addEventListener('toggle',e=>{if(e.target.open)hide(false)});
  document.addEventListener('visibilitychange',()=>{if(document.hidden&&video)video.pause()});
  window.addEventListener('resize',()=>{if(!panel.hidden)dock()});
  window.addEventListener('pagehide',()=>hide(false));
  function welcome(){
    if(!panel.hidden||sessionSeen()||!wide.matches||reduce.matches||navigator.connection?.saveData||/^(slow-2g|2g|3g)$/.test(navigator.connection?.effectiveType||'')||document.hidden||!stage)return;
    const focused=document.activeElement;
    if(focused&&focused!==document.body&&focused!==document.documentElement)return;
    if(document.getElementById('website-guide-panel')?.hidden===false||document.getElementById('menu')?.getAttribute('aria-expanded')==='true'||document.querySelector('.r5-product')?.open)return;
    const r=stage.getBoundingClientRect();
    if(r.top<0||r.top>innerHeight*.55||r.width<330)return;
    if(dock())show();
  }
  // Bounded attempts after deferred script, plus load: a slow unrelated resource
  // or incidental pointer movement no longer prevents the cinematic welcome.
  // Video remains entirely click-to-play; small viewports retain the visible link.
  setTimeout(welcome,600);setTimeout(welcome,1500);
  if(document.readyState!=='complete')window.addEventListener('load',()=>setTimeout(welcome,200),{once:true});
})();
