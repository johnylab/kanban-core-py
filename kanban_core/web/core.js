/* kanban-core: utilitários e componentes comuns a todos os quadros (sem dependências). Espera a constante TOKEN definida pela página. */
const $=s=>document.querySelector(s);
const PREFIXO=typeof BASE==="string"?BASE:"",ABAS=typeof QUADROS==="object"&&QUADROS?QUADROS:[];  /* prefixo do quadro quando vários dividem o servidor (multi.py) */
const api=async(p,o={})=>{const r=await fetch(PREFIXO+p,{...o,headers:{"X-Token":TOKEN,"Content-Type":"application/json"}});
  const j=await r.json().catch(()=>({}));if(r.status===403&&/token/.test(j.erro||"")){aviso("erro","Servidor reiniciado: recarregando…");setTimeout(()=>location.reload(),600)}
  if(!r.ok)throw new Error(j.erro||j.saida||r.status);return j};
const post=(p,b)=>api(p,{method:"POST",body:JSON.stringify(b)});
/* avisos: confirmação rotineira vai ao rodapé (4 s); erro e saída longa viram toast no topo à direita (10 s, pausa sob o mouse) */
let tRod,tToast;
function aviso(tipo,texto,opt){opt=opt||{};
  if(tipo==="rodape"){const r=$("#rod-msg");r.textContent=texto;clearTimeout(tRod);tRod=setTimeout(()=>r.textContent="",4000);return}
  const t=$("#toast");t.className="toast "+tipo;t.setAttribute("role",tipo==="erro"?"alert":"status");
  const sp=el("span",null,texto),x=el("button","ghost","✕");x.title=x.ariaLabel="Fechar";x.onclick=()=>{t.hidden=true;clearTimeout(tToast)};
  t.replaceChildren(sp,...(opt.acao?[(()=>{const b=el("button","ghost",opt.acao.rotulo);b.onclick=()=>{t.hidden=true;opt.acao.fn()};return b})()]:[]),...(opt.detalhe?[(()=>{const b=el("button","ghost","Ver detalhe");b.onclick=()=>{t.hidden=true;caixa(opt.titulo||"Detalhe",opt.detalhe)};return b})()]:[]),x);t.hidden=false;
  let resta=tipo==="erro"?10000:6000,ini=Date.now();const arma=()=>{ini=Date.now();clearTimeout(tToast);tToast=setTimeout(()=>t.hidden=true,resta)};arma();
  t.onmouseenter=()=>{clearTimeout(tToast);resta-=Date.now()-ini};t.onmouseleave=arma}
/* saída de uma ação: uma linha vai ao rodapé; várias viram toast com "Ver detalhe" */
const saida=(txt,padrao)=>{txt=(txt||"").trim();if(!txt)return aviso("rodape",padrao||"ok");const l=txt.split("\n");
  l.length>1||txt.length>140?aviso("ok",l[0].slice(0,140),{detalhe:txt}):aviso("rodape",txt)};
const msg=t=>aviso("rodape",t);
function caixa(titulo,corpo){$("#dmt").textContent=titulo;const b=$("#dmb");typeof corpo==="string"?(b.innerHTML="",b.append(el("pre",null,corpo))):b.replaceChildren(corpo);$("#dm").showModal()}
$("#dmx").onclick=()=>$("#dm").close();
const el=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e};
const hoje=()=>{const d=new Date();return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")},fd=d=>d.slice(8)+"/"+d.slice(5,7);
const slug=s=>s.normalize("NFD").replace(/[̀-ͯ]/g,"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"").slice(0,40).replace(/-$/,"");

function md(src){
  const E=s=>s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
  const inl=s=>{
    const cs=[];
    s=s.replace(/`+([^`]+?)`+/g,(_,c)=>{cs.push(c);return "\u0000"+(cs.length-1)+"\u0000"});
    s=E(s)
      .replace(/!?\[([^\]]+)\]\(((?:https?:|mailto:)[^)\s]+)\)/g,'<a href="$2" target="_blank" rel="noopener">$1</a>')
      .replace(/(^|[\s(])(https?:\/\/[^\s<)]+[^\s<).,;:!?])/g,'$1<a href="$2" target="_blank" rel="noopener">$2</a>')
      .replace(/\*\*\*([^*]+)\*\*\*/g,"<strong><em>$1</em></strong>")
      .replace(/\*\*([^*]+)\*\*|__([^_]+)__/g,(_,a,b)=>"<strong>"+(a||b)+"</strong>")
      .replace(/(^|[^*\w])\*([^*\s](?:[^*]*[^*\s])?)\*(?!\w)/g,"$1<em>$2</em>")
      .replace(/(^|[^_\w])_([^_\s](?:[^_]*[^_\s])?)_(?!\w)/g,"$1<em>$2</em>")
      .replace(/~~([^~]+)~~/g,"<del>$1</del>");
    return s.replace(/\u0000(\d+)\u0000/g,(_,i)=>"<code>"+E(cs[i])+"</code>")};
  const cells=l=>l.trim().replace(/^\|/,"").replace(/\|$/,"").split(/(?<!\\)\|/).map(c=>c.trim().replace(/\\\|/g,"|"));
  const SEP=/^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/, LI=/^(\s*)([-*+]|\d+[.)])\s+(.*)/;
  const bloco=l=>/^\s*(```|~~~|#{1,6}\s|>|([-*_])\2\2+\s*$)/.test(l)||LI.test(l);
  const L=src.replace(/\r/g,"").split("\n"),out=[];let i=0;
  while(i<L.length){
    const ln=L[i];let m;
    if(m=ln.match(/^\s*(```|~~~)/)){const f=m[1],c=[];i++;while(i<L.length&&!L[i].trim().startsWith(f)){c.push(L[i]);i++}i++;
      out.push("<pre><code>"+E(c.join("\n"))+"</code></pre>");continue}
    if(m=ln.match(/^(#{1,6})\s+(.*?)\s*#*\s*$/)){out.push("<h"+m[1].length+">"+inl(m[2])+"</h"+m[1].length+">");i++;continue}
    if(/^\s*([-*_])\1\1+\s*$/.test(ln)){out.push("<hr>");i++;continue}
    if(ln.includes("|")&&i+1<L.length&&SEP.test(L[i+1])&&L[i+1].includes("-")){
      const h=cells(ln),al=cells(L[i+1]).map(c=>/^:-+:$/.test(c)?"center":/-:$/.test(c)?"right":"");i+=2;
      const row=(a,t)=>"<tr>"+a.map((c,k)=>"<"+t+(al[k]?' style="text-align:'+al[k]+'"':"")+">"+inl(c)+"</"+t+">").join("")+"</tr>";
      let t="<table><thead>"+row(h,"th")+"</thead><tbody>";
      while(i<L.length&&L[i].trim()&&L[i].includes("|")){t+=row(cells(L[i]),"td");i++}
      out.push(t+"</tbody></table>");continue}
    if(/^\s*>/.test(ln)){const q=[];while(i<L.length&&/^\s*>/.test(L[i])){q.push(L[i].replace(/^\s*>\s?/,""));i++}
      out.push("<blockquote>"+md(q.join("\n"))+"</blockquote>");continue}
    if(LI.test(ln)){
      const it=[];
      while(i<L.length){
        if(m=L[i].match(LI)){it.push({ind:m[1].replace(/\t/g,"    ").length,tag:/\d/.test(m[2])?"ol":"ul",tx:m[3]});i++}
        else if(L[i].trim()&&/^\s{2,}\S/.test(L[i])&&it.length&&!bloco(L[i])){it[it.length-1].tx+=" "+L[i].trim();i++}
        else if(!L[i].trim()){let j=i;while(j<L.length&&!L[j].trim())j++;if(j<L.length&&LI.test(L[j]))i=j;else break}
        else break}
      let h="";const st=[];
      for(const x of it){
        while(st.length&&x.ind<st[st.length-1].ind)h+="</li></"+st.pop().tag+">";
        const top=st[st.length-1];
        if(!top||x.ind>top.ind){h+="<"+x.tag+">";st.push({ind:x.ind,tag:x.tag})}else if(x.tag!==top.tag){h+="</li></"+top.tag+"><"+x.tag+">";top.tag=x.tag}else h+="</li>";
        const t=x.tx.match(/^\[([ xX])\]\s+(.*)/);
        h+=t?'<li class="tk"><input type="checkbox" disabled'+(t[1]!==" "?" checked":"")+"> "+inl(t[2]):"<li>"+inl(x.tx)}
      while(st.length)h+="</li></"+st.pop().tag+">";
      out.push(h);continue}
    if(!ln.trim()){i++;continue}
    const p=[];
    while(i<L.length&&L[i].trim()&&!bloco(L[i])&&!(L[i].includes("|")&&i+1<L.length&&SEP.test(L[i+1]))){p.push(L[i]);i++}
    if(!p.length){p.push(L[i]);i++}
    out.push("<p>"+p.map((l,k)=>inl(l.trim())+(k<p.length-1?(/( {2,}|\\)$/.test(l)?"<br>":" "):"")).join("")+"</p>")}
  return out.join("\n")}
md.inl=s=>{const d=md(s);return d.replace(/^<p>([\s\S]*)<\/p>$/,"$1")};

const chip=(t,c,title)=>{const e=el("span","chip "+(c||""),t);if(title)e.title=title;return e};
const dm=d=>d?d.slice(8)+"/"+d.slice(5,7):"";
function resumo(...partes){const d=el("div","sum");partes.forEach(([n,t])=>{const s=el("span");const b=el("b",null,n);s.append(b," "+t);d.append(s)});return d}
document.querySelectorAll("dialog").forEach(d=>{let ini=false;
  const fora=e=>{const r=d.getBoundingClientRect();return e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom};
  d.addEventListener("mousedown",e=>{ini=fora(e)});
  d.addEventListener("click",e=>{if(ini&&fora(e)&&!((g=>g&&g.value.trim())(d.dataset.guard&&$(d.dataset.guard))))d.close();ini=false})});
const acao=(nome,dados)=>post("/api/acao",{nome,dados});  /* ações do quadro: lista fechada no quadro.json */
