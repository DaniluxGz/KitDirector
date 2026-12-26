motionScene(({D,card,text,connect,counter,chart,reveal})=>{
 const k=D/8;
 const show=(el,t)=>reveal(el,t*k,.42*k);
 ['Servicio A','Servicio B','Servicio C'].forEach((label,i)=>{
  const y=154+275*i;
  connect(488,y+110,795,440+100*i,(.42+i*.26)*k,(1.25+i*.26)*k);
  show(card(268,y,220,220),i*.19);
  show(text(label,296,y+92,28),i*.19+.05);
 });
 show(card(795,171,875,738),1);
 show(text('Gasto acumulado',876,243,44),1.28);
 show(text('Ejemplo  ·  3 servicios de USD 10 al mes',876,310,32,'#c2c7d0'),1.48);
 show(counter(870,369,130,0,360,2*k,6.6*k,'USD '),1.78);
 chart(Array.from({length:13},(_,i)=>i*30),880,565,690,180,2*k,6.6*k);
 show(text('Inicio',873,786,32,'#c2c7d0'),2);
 show(text('12 meses',1428,786,32,'#d8e4ff'),6.35);
});