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
  const sessionKey='turbine.r66.p3.film.welcome';
  let video=null, dismissed=false;
  function sessionSeen(){if(dismissed)return true;try{return sessionStorage.getItem(sessionKey)==='1'}catch{return false}}
  function remember(){dismissed=true;try{sessionStorage.setItem(sessionKey,'1')}catch{}}
  function clearVideo(){if(!video)return;const old=video;video=null;old.pause();old.removeAttribute('src');old.load();old.remove()}
  function reset(){clearVideo();poster.hidden=false;end.hidden=true;status.hidden=true;status.textContent='';fallback.hidden=true}
  function place(){
    const centred=wide.matches;
    const parent=centred?document.body:stage;
    if(!parent)return false;
    const focused=panel.contains(document.activeElement)?document.activeElement:null;
    panel.classList.toggle('r66-film--centred',centred);
    if(panel.parentElement!==parent){
      if(centred)parent.append(panel);else parent.prepend(panel);
      focused?.focus({preventScroll:true});
    }
    return centred;
  }
  function show(manual=false){
    if(!panel.hidden)return;
    reset();const centred=place();if(!image.getAttribute('src'))image.src=image.dataset.src;
    panel.hidden=false;launch.setAttribute('aria-expanded','true');
    if(manual){poster.focus({preventScroll:true});if(!centred)panel.scrollIntoView({block:'nearest',behavior:'instant'})}
  }
  // Only an explicit dismissal or genuine playback completion acknowledges
  // the welcome. Opening, scrolling, navigation and reload do not count.
  function hide(restore=false,acknowledge=true){if(panel.hidden)return;const hadFocus=panel.contains(document.activeElement);panel.hidden=true;reset();launch.setAttribute('aria-expanded','false');if(acknowledge){remember();if(restore||hadFocus)launch.focus({preventScroll:true})}}
  function message(t){status.textContent=t;status.hidden=false}
  function play(){
    clearVideo();end.hidden=true;poster.hidden=true;fallback.hidden=true;status.hidden=true;
    const el=document.createElement('video');video=el;
    el.controls=true;el.playsInline=true;el.defaultMuted=false;el.muted=false;el.volume=1;el.preload='none';el.setAttribute('aria-label','TURBINE promotional film');el.poster=image.dataset.src;
    el.addEventListener('ended',()=>{if(video!==el)return;remember();clearVideo();end.hidden=false;status.hidden=true;if(panel.contains(document.activeElement)||document.activeElement===document.body)end.querySelector('a').focus({preventScroll:true})});
    el.addEventListener('error',()=>{if(video!==el)return;clearVideo();poster.hidden=false;message('Video could not load. Try again or open the video directly.');fallback.hidden=false;poster.focus({preventScroll:true})});
    screen.insertBefore(el,end);el.src=panel.dataset.video;el.focus({preventScroll:true});
    const attempt=el.play();if(attempt)attempt.catch(()=>{if(video===el)message('Press play in the video controls to start with sound.')});
  }
  // Static href remains a working media link even when this enhancement fails to load.
  launch.setAttribute('role','button');
  launch.setAttribute('aria-controls','r66-film');
  launch.setAttribute('aria-expanded','false');
  launch.addEventListener('click',e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();panel.hidden?show(true):hide(true)});
  launch.addEventListener('keydown',e=>{if(e.key===' '){e.preventDefault();launch.click()}});
  close.addEventListener('click',()=>hide(true));poster.addEventListener('click',play);replay.addEventListener('click',play);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden)hide(panel.contains(document.activeElement))});
  // Keep the desktop cinema persistent during ordinary site interactions.
  // Preserve the existing compact mobile menu/guide coordination.
  for(const id of ['website-guide-trigger','menu'])document.getElementById(id)?.addEventListener('click',()=>{if(!wide.matches)hide(false,false)});
  document.querySelector('.r5-product')?.addEventListener('toggle',e=>{if(e.target.open&&!wide.matches)hide(false,false)});
  document.addEventListener('visibilitychange',()=>{if(document.hidden&&video)video.pause()});
  window.addEventListener('resize',()=>{if(!panel.hidden)place()});
  window.addEventListener('pagehide',()=>hide(false,false));
  window.addEventListener('pageshow',e=>{if(e.persisted)setTimeout(welcome,100)});
  function welcome(){
    if(!panel.hidden||sessionSeen()||!wide.matches||reduce.matches||navigator.connection?.saveData||/^(slow-2g|2g|3g)$/.test(navigator.connection?.effectiveType||'')||document.hidden||!stage)return;
    const focused=document.activeElement;
    if(focused&&focused!==document.body&&focused!==document.documentElement)return;
    if(document.getElementById('website-guide-panel')?.hidden===false||document.getElementById('menu')?.getAttribute('aria-expanded')==='true'||document.querySelector('.r5-product')?.open)return;
    show();
  }
  // First-visit desktop welcome is independent of scroll position. It is a
  // non-modal fixed panel: no backdrop, focus trap, or page scroll lock.
  // Video and sound begin only in the visitor's explicit play interaction.
  setTimeout(welcome,600);setTimeout(welcome,1500);
  if(document.readyState!=='complete')window.addEventListener('load',()=>setTimeout(welcome,200),{once:true});
})();
