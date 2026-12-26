(() => {
 const root=document.querySelector('main[data-composition-id]');
 const D=+root.dataset.duration, tl=gsap.timeline({paused:true}), jobs=[];
 const phase=(t,a,b)=>Math.min(1,Math.max(0,(t-a)/(b-a)));
 function box(cls,x,y,w,h,tag='div'){
  const el=document.createElement(tag);el.className=cls;
  Object.assign(el.style,{left:x+'px',top:y+'px',width:w==null?'auto':w+'px',height:h==null?'auto':h+'px'});
  root.append(el);return el;
 }
 const card=(x,y,w,h)=>box('glass',x,y,w,h);
 function text(str,x,y,size,color='#f6f7ff'){
  const e=box('',x,y);e.textContent=str;Object.assign(e.style,{fontSize:size+'px',color,whiteSpace:'nowrap'});return e;
 }
 function logo(name,x,y,s){
  const e=box('brand glass',x,y,s,s), img=document.createElement('img');
  img.alt=name;img.src='assets/logos/'+name+'.png';e.append(img);return e;
 }
 function counter(x,y,size,v0,v1,a,b,prefix='',suffix=''){
  const el=text('',x,y,size);el.className='num';
  jobs.push(t=>el.textContent=prefix+Math.round(v0+(v1-v0)*phase(t,a,b))+suffix);return el;
 }
 function line(d,a,b,color,width){
  const ns='http://www.w3.org/2000/svg',e=document.createElementNS(ns,'svg'),p=document.createElementNS(ns,'path');
  e.setAttribute('width',1920);e.setAttribute('height',1080);e.style.inset='0';
  for(const [k,v] of Object.entries({d,fill:'none',stroke:color,'stroke-width':width,pathLength:1,'stroke-dasharray':'1 1'}))p.setAttribute(k,v);
  p.style.filter='drop-shadow(0 0 6px '+color+'77)';e.append(p);root.append(e);
  jobs.push(t=>{p.style.strokeDashoffset=1-phase(t,a,b);p.style.opacity=t<=a?0:1});return e;
 }
 const connect=(x,y,X,Y,a,b,c='#ff944c')=>line('M'+x+' '+y+' C'+[(x+X)/2,y,(x+X)/2,Y,X,Y].join(' '),a,b,c,4);
 function chart(values,x,y,w,h,a,b,c='#d8e4ff'){
  const lo=Math.min(0,...values),hi=Math.max(0,...values);
  return line(values.map((v,i)=>(i?'L':'M')+(x+w*i/(values.length-1))+' '+(y+h*(hi-v)/(hi-lo||1))).join(' '),a,b,c,6);
 }
 function reveal(e,a,d=.42){
  tl.fromTo(e,{opacity:0,y:20},{opacity:1,y:0,duration:d,ease:'power3.out'},a);return e;
 }
 // Drive computed values through a property setter even for silent seeks.
 function run(fn){
  fn({root,D,tl,box,card,text,logo,counter,connect,chart,reveal,frame:f=>jobs.push(f),phase});
  const clock={get value(){return 0},set value(t){for(const f of jobs)f(t)}};
  clock.value=0;tl.to(clock,{value:D,duration:D,ease:'none'},0);
  (window.__timelines ||= {})[root.dataset.compositionId]=tl;
 }
 window.motionScene=run;
})();
