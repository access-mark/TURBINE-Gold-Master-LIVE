/* WEB-01 R19: registration client. Activation requires a separately approved service and privacy release. */
(()=>{
  'use strict';
  const form=document.getElementById('f500-registration-form');
  if(!form)return;
  const fields=document.getElementById('f500-registration-fields');
  const submit=document.getElementById('f500-reg-submit');
  const state=document.getElementById('f500-registration-state');
  const status=document.getElementById('f500-registration-status');
  const intro=document.getElementById('f500-registration-intro');
  // Closed by design. A qualified release must explicitly bind the verified API and privacy notice version.
  const config=Object.freeze({enabled:false,apiBase:'',privacyNoticeVersion:''});
  let ready=false,busy=false;
  const tell=message=>{status.textContent=message;};
  function close(message){ready=false;fields.disabled=true;submit.disabled=true;submit.textContent='Pre-registration unavailable';state.textContent='Not open';tell(message);}
  async function call(url,options={}){
    const controller=new AbortController();
    const timeout=window.setTimeout(()=>controller.abort(),12000);
    try{return await fetch(url,{...options,credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',signal:controller.signal});}
    finally{clearTimeout(timeout);}
  }
  form.addEventListener('submit',async e=>{
    e.preventDefault();
    if(!ready||busy)return;
    const get=id=>document.getElementById(id);
    const name=get('f500-reg-name'),email=get('f500-reg-email'),business=get('f500-reg-business');
    for(const input of [name,email,business]) input.value=input.value.trim();
    if(!form.reportValidity())return;
    const capacity=get('f500-reg-stage').value;
    if(!['','sole-proprietor','startup','small-business','growing-business','unsure'].includes(capacity))return;
    if(!get('f500-reg-consent').checked)return;
    const payload={name:name.value,email:email.value,business:business.value,capacity:capacity||null,consent:true,privacy_notice_version:config.privacyNoticeVersion,consent_purpose:'founding500-interest',source:'website-founding500'};
    busy=true;fields.disabled=true;submit.disabled=true;submit.textContent='Submitting interest...';tell('Submitting your interest. Please do not resubmit.');
    try{
      const response=await call(config.apiBase+'/registrations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      if(response.status===202){
        const result=await response.json();
        if(result?.status!=='verification_pending')throw new Error('Unexpected receipt');
        form.reset();ready=false;state.textContent='Request received';submit.textContent='Request received';intro.textContent='Check your email for the verification step. No membership or beta allocation has been created.';
        tell('If eligible, verification instructions will be sent to the address supplied. Your interest is not an allocation or a subscription.');return;
      }
      if(response.status===403||response.status===409||response.status===503){close('Pre-registration is currently unavailable. No place has been reserved.');return;}
      if(response.status===429){tell('Too many requests. Please try again later.');return;}
      if(response.status===400||response.status===422){tell('Please check your details and try again.');return;}
      throw new Error('Unconfirmed receipt');
    }catch(_){tell('We could not confirm receipt. Please try again later. No membership or allocation has been confirmed.');}
    finally{busy=false;if(ready){fields.disabled=false;submit.disabled=false;submit.textContent='Register interest';}}
  });
  async function initialise(){
    if(!config.enabled)return;
    // No query-string, local-storage, or user-supplied endpoint override.
    // The production host and notice version must be explicitly bound by a reviewed release.
    if(location.origin!=='https://www.turbine-os.com'||config.apiBase!=='https://api.turbine-os.com/v1/founding-500'||!/^[-a-zA-Z0-9.]{1,80}$/.test(config.privacyNoticeVersion)){close('Pre-registration has not been authorised.');return;}
    try{
      const response=await call(config.apiBase+'/status',{method:'GET',headers:{Accept:'application/json'}});
      if(!response.ok)throw new Error('Unavailable');
      const result=await response.json();
      if(result?.state!=='open'||result?.privacy_notice_version!==config.privacyNoticeVersion)throw new Error('Closed or privacy mismatch');
      ready=true;fields.disabled=false;submit.disabled=false;submit.textContent='Register interest';state.textContent='Interest list open';intro.textContent='Enter your details to receive Founding 500 updates and eligible beta invitations.';tell('You will need to verify your email. No place is reserved by registering interest.');
    }catch(_){close('Pre-registration is currently unavailable. Please check back later.');}
  }
  initialise();
})();
