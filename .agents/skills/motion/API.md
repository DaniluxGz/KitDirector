Write scene.js as a single motionScene(({D,tl,root,box,card,text,logo,connect,counter,chart,reveal,frame,phase})=>{ ... }); callback. D seconds, paused GSAP tl already registered and padded. Coordinates in 1920×1080 px from top left. DOM order is paint order. All visual helpers return an element. Use tl for custom animation, keep end times <=D.
- card(x,y,w,h), logo(stem,x,y,size) includes glass, text(string,x,y,px,color), box(cssClass,x,y,w,h) for custom markup/styles.
- reveal(element,start,duration=.42) fades and lifts. connect(x,y,X,Y,start,end,hexColor) draws a curved line between exact coordinates. Draw connectors before cards.
- counter(x,y,fontPx,from,to,start,end,prefix='',suffix='') linear integers. chart(array,x,y,w,h,start,end,hexColor) equally spaced line samples, min 2, baseline includes zero. Use six-digit hex. Never invent facts.
- frame(t=>{...}) deterministic callback on every seek; phase(t,start,end) returns 0–1. Use end>start. No random values or autoplay. Write custom CSS, DOM, canvas or GSAP when needed. For other layouts retain existing free creation workflow.
Example:
motionScene(({D,card,text,counter,reveal})=>{
  reveal(card(460,300,1000,480),0);
  reveal(text('Ahorro',560,385,48),.06*D);
  reveal(counter(550,475,152,0,240,.12*D,.8*D,'USD '),.1*D);
});
