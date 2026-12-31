(function(root){
 'use strict';
 if(typeof module!=='undefined')require('./opencc-data');
 const characters=new Map(),phrases=new Map();
 for(const line of root.SealCraftOpenCC.split('\n')){
  if(!line||line.startsWith('#'))continue;
  const [key,value]=line.split('\t');
  if(Array.from(key).length===1)characters.set(key,value.split(' '));
  else phrases.set(key,value.split(' ')[0]);
 }

 function readings(char,preferredChar){
  const variants=characters.get(char)||[];
  const ordered=new Set([char]);
  if(variants.includes(preferredChar))ordered.add(preferredChar);
  for(const variant of variants)ordered.add(variant);
  return [...ordered];
 }

 // Match the longest phrase at each position without changing occurrence indices.
 function preferred(tokens){
  const result=[];
  for(let i=0;i<tokens.length;){
   let match;
   for(let end=tokens.length;end>i+1;end--){
    const phrase=phrases.get(tokens.slice(i,end).join(''));
    if(phrase&&Array.from(phrase).length===end-i){
     match=Array.from(phrase);
     break;
    }
   }
   if(!match)match=[characters.get(tokens[i])?.[0]||tokens[i]];
   result.push(...match);
   i+=match.length;
  }
  return result;
 }

 const api={readings,preferred};
 if(typeof module!=='undefined')module.exports=api;
 else root.Traditional=api;
})(globalThis);
