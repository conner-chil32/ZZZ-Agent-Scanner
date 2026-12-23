// Shared by the four breakdown pages: markers, colors, sizes, screens and the copy button.
const $=i=>document.getElementById(i);
const lum=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4).reduce((s,c,i)=>s+c*[.2126,.7152,.0722][i],0);
const ratio=(a,b)=>{const [x,y]=[lum(a),lum(b)].sort((p,q)=>p-q);return ((y+.05)/(x+.05)).toFixed(1)};
const put=async(text,box,done)=>{try{await navigator.clipboard.writeText(text);box.textContent=done}catch{box.textContent='Copying was blocked. Select the text instead.'}};

// pins: [left %, top %, name, note]. colors: [name, variable, dark, light, use, is it text]. facts: [name, size]. shots: [file, name, note].
function breakdown({pins,colors,facts,shots}){
  $('spots').innerHTML=pins.map((p,i)=>`<span class="pin" aria-hidden="true" style="left:${p[0]}%;top:${p[1]}%">${i+1}</span>`).join('');
  $('pins').innerHTML=pins.map((p,i)=>`<li><span class="pin" aria-hidden="true">${i+1}</span><span><b>${p[2]}.</b> ${p[3]}</span></li>`).join('');
  const page=colors[0];
  $('sw').innerHTML=colors.map(c=>`<div><div class="pair">${(c[2]==c[3]?[2]:[2,3]).map(k=>`<button data-c="${c[k]}" aria-label="Copy ${c[0]}, ${c[k]}" style="background:${c[k]};color:${lum(c[k])>.2?'#000':'#fff'}">${c[k]}</button>`).join('')}</div><div><b>${c[0]}</b> <code class="small">${c[1]}</code><br><span class="small">${c[4]}${c[5]?`. Contrast on the page: ${ratio(c[2],page[2])} dark, ${ratio(c[3],page[3])} light`:''}</span></div></div>`).join('');
  $('sw').onclick=e=>{const c=e.target.dataset.c;if(c)put(c,$('copied'),'Copied '+c)};
  $('facts').innerHTML=facts.map(r=>`<tr><td>${r[0]}</td><td>${r[1]}</td></tr>`).join('');
  $('gal').innerHTML=shots.map((s,i)=>`<figure><button data-i="${i}" aria-label="Enlarge ${s[1]}"><img src="images/${s[0]}.webp" loading="lazy" alt="${s[1]} screen"></button><figcaption><b>${s[1]}.</b> ${s[2]}</figcaption></figure>`).join('');
  const big=$('big'),im=big.querySelector('img');
  $('gal').onclick=e=>{const b=e.target.closest('button');if(b){const s=shots[b.dataset.i];im.src=`images/${s[0]}.webp`;im.alt=s[1]+' screen';$('cap').textContent=s[1];big.showModal()}};
  $('shut').onclick=()=>big.close();big.onclick=e=>{if(e.target==big)big.close()};
  $('code').textContent=$('kit').textContent.trim();
  $('copy').onclick=()=>put($('code').textContent,$('copy'),'Copied');
}
