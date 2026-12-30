/* Keep every record; order a page by nearest silhouette, with stable ties. */
(function(root,factory){
 const order=factory();
 if(typeof module!=='undefined')module.exports=order;else root.orderSimilarForms=order;
})(globalThis,function(){
 'use strict';
 return function orderSimilarForms(signatures){
  const pending=[],unmeasured=[],ordered=[];
  signatures.forEach((signature,i)=>(signature?pending:unmeasured).push(i));
  while(pending.length){
   const previous=signatures[ordered.at(-1)];
   let nearest=0,best=Infinity;
   if(previous)for(const [i,index] of pending.entries()){
    const distance=previous.reduce((sum,value,j)=>sum+Math.abs(value-signatures[index][j]),0);
    if(distance<best){best=distance;nearest=i}
   }
   ordered.push(pending.splice(nearest,1)[0]);
  }
  return [...ordered,...unmeasured];
 };
});
