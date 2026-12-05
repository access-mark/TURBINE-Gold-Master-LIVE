(()=>{
  'use strict';
  const button=document.getElementById('website-guide-trigger');
  const panel=document.getElementById('website-guide-panel');
  const close=document.getElementById('website-guide-close');
  if(!button||!panel||!close)return;
  const guideHeading=panel.querySelector('.website-guide-head h2');
  const guideIntro=panel.querySelector('p');
  if(guideHeading){guideHeading.id='website-guide-heading';panel.setAttribute('aria-labelledby',guideHeading.id)}
  if(guideIntro){guideIntro.id='website-guide-intro';panel.setAttribute('aria-describedby',guideIntro.id)}
  // The compact menu and website guide must not remain open together.
  const navMenu=document.getElementById('menu');
  navMenu?.addEventListener('click',()=>{if(!panel.hidden)hide(false)});


  // R5: keep the Guide in the header at all widths, so it cannot cover page controls.
  const headerActions=document.querySelector('.header .actions');
  const menu=headerActions?.querySelector('.menu');
  if(headerActions)headerActions.insertBefore(button,menu||null);
  button.classList.add('guide-in-header');
  button.setAttribute('aria-label','Guide me — open website journey guide');
  button.setAttribute('title','Guide me — open website journey guide');
  const product=document.querySelector('.r5-product');
  product?.addEventListener('toggle',()=>{if(product.open&&!panel.hidden)hide(false)});
  const hide=(focus=false)=>{panel.hidden=true;button.setAttribute('aria-expanded','false');button.setAttribute('aria-label','Guide me — open website journey guide');if(focus)button.focus();window.TURBINE_Telemetry?.emit('website_guide_close')};
  const show=()=>{if(product)product.open=false;if(navMenu?.getAttribute('aria-expanded')==='true')navMenu.click();panel.hidden=false;button.setAttribute('aria-expanded','true');button.setAttribute('aria-label','Guide me — close website journey guide');close.focus();window.TURBINE_Telemetry?.emit('website_guide_open')};
  button.addEventListener('click',()=>panel.hidden?show():hide(true));
  close.addEventListener('click',()=>hide(true));
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden)hide(true)});
  document.addEventListener('pointerdown',e=>{if(!panel.hidden&&!panel.contains(e.target)&&!button.contains(e.target))hide()});
  // Non-modal guide: do not leave an overlay open after keyboard focus leaves it.
  document.addEventListener('focusin',e=>{if(!panel.hidden&&!panel.contains(e.target)&&!button.contains(e.target))hide(false)});
})();
