/* kanban-core: quadro genérico guiado por /api/quadro (colunas, visões, chips, painel, novo) e /api/state. O quadro não precisa de JS. */
let Q=null,EST={cartoes:[]},VISAO="",CUR=null,VERS="";const FIL={},pend={};
const rota=()=>{const p=location.pathname.slice(PREFIXO.length).split("/").filter(Boolean),u=new URLSearchParams(location.search),c=p[0]==="tarefa"||p[0]==="cartao";
  return{visao:c?"":p[0]||"",id:c?decodeURIComponent(p[1]||""):"",f:Object.fromEntries(u)}};
const visaoDe=k=>Q.visoes[k]||{},vNomes=()=>Object.keys(Q.visoes||{});
const campo=(c,k)=>c[k]==null?"":String(c[k]);
function empurra(replace){const f=new URLSearchParams();Object.entries(FIL).forEach(([k,v])=>{if(v)f.set(k,v)});
  const url=PREFIXO+(CUR?"/tarefa/"+encodeURIComponent(CUR):"/"+VISAO)+(f.toString()?"?"+f:"");
  if(url!==location.pathname+location.search)try{history[replace?"replaceState":"pushState"](null,"",url)}catch(e){}}
/* vários quadros no mesmo servidor: abas de projeto no cabeçalho (cada aba é uma página própria; o nome do quadro deixa de repetir) */
function abasProjeto(){const n=$("#projetos");$("#brand").href=PREFIXO+"/";if(ABAS.length<2)return;
  n.replaceChildren(...ABAS.map(a=>{const x=el("a",a.prefixo===PREFIXO?"on":"",a.nome);x.href=a.prefixo+"/";if(a.prefixo===PREFIXO)x.setAttribute("aria-current","page");return x}));
  n.hidden=false;$("#brand").hidden=true}
async function load(silencioso){
  const p=new URLSearchParams({visao:VISAO});(Q.filtros||[]).forEach(k=>{if(FIL[k])p.set(k,FIL[k])});
  try{EST=await api("/api/state?"+p);VERS=EST.versao}catch(e){if(!silencioso)aviso("erro",e.message);return false}
  render();painelLateral();if(CUR)syncPainel();return true}
const busca=c=>{const q=($("#q").value||"").toLowerCase();return!q||(campo(c,Q.cartao.titulo)+campo(c,"id")).toLowerCase().includes(q)};
const achar=id=>EST.cartoes.find(c=>c.id===id);

/* painel lateral: blocos resolvidos no servidor (/api/painel); aberto/fechado por quadro e aba, guardado neste navegador; p alterna; abaixo de 1280 px é gaveta */
let PL=null,PLV="";
const PLK=()=>"pl:"+Q.id+":"+VISAO,plPref=()=>{try{return localStorage.getItem(PLK())}catch(e){return null}},plSalva=v=>{try{localStorage.setItem(PLK(),v?"1":"0")}catch(e){}};
const plAberto=()=>{const p=plPref();return p!=null?p==="1":!!(PL&&PL.aberto&&matchMedia("(min-width:1280px)").matches)};
function blocoEl(b){const s=el("section","side-block"),h=el("h3",null,b.titulo||"");s.dataset.tipo=b.tipo;h.id="sb-"+b.id;s.setAttribute("aria-labelledby",h.id);if(b.titulo)s.append(h);else s.removeAttribute("aria-labelledby"),s.setAttribute("aria-label",b.tipo);
  const lista=(itens,compacta)=>{const u=el("ul");itens.forEach(i=>{const li=el("li",compacta?"compact":""),t=i.id?el("button"):el("span");t.append(i.titulo);if((i.sub||[]).length){const sl=el("span","sub-lin");i.sub.forEach(x=>sl.append(el("span","sub",x)));t.append(sl)}if(i.id)t.onclick=()=>{limpaFiltros();abrir(i.id)};li.append(t);u.append(li)});return u};
  if(b.tipo==="indicador"){const i=b.indicador;if(i.tipo==="progresso"){const bar=el("div","bar"),f=el("i");f.style.width=(i.total?i.valor*100/i.total:0)+"%";bar.append(f);const ln=el("div","ind-lin");ln.append(el("strong",null,i.rotulo),...(i.texto?[el("span","mut",i.texto)]:[]));s.append(bar,ln)}else s.append(el("p",i.tipo==="texto"?"mut":"",i.rotulo+(i.valor!=null&&i.tipo!=="texto"?": "+i.valor:"")))}
  else if(b.tipo==="indicadores"){b.itens.forEach(i=>s.append(el("p","mut ind-txt",i.rotulo)))}
  else if(b.tipo==="grafico"){const mx=Math.max(...b.itens.map(i=>i.n)),d=el("div","chart");b.itens.forEach(i=>{const l=el("div","chart-row"),bar=el("div","bar"),f=el("i");f.style.width=(i.n*100/mx)+"%";bar.append(f);l.append(el("span","chart-l",i.rotulo),bar,el("b",null,String(i.n)));d.append(l)});s.append(d)}
  else if(b.tipo==="calendario"){const t=el("table","cal"),th=el("tr");"SDTQQSS".split("").forEach((x,i)=>th.append(el("th",null,"DSTQQSS"[i])));
    const hd=el("thead");hd.append(th);const tb=el("tbody");let r=el("tr");for(let k=0;k<(b.primeiro+1)%7;k++)r.append(el("td"));let col=(b.primeiro+1)%7;
    for(let d=1;d<=b.dias_no_mes;d++){const td=el("td",null,String(d)),m=b.marcados[String(d)];if(m){td.className="mark";td.title=m.join("\n");td.setAttribute("aria-label",d+": "+m.join(", "))}if(d===b.hoje)td.classList.add("hoje");r.append(td);if(++col%7===0){tb.append(r);r=el("tr")}}
    if(r.children.length)tb.append(r);t.append(hd,tb);s.append(el("p","mut",b.mes.split("-").reverse().join("/")),t)}
  else if(b.tipo==="acao"){const bt=el("button","primary",b.rotulo);bt.onclick=novo;s.append(bt)}
  else if(b.tipo==="resumo"){const d=el("div","stats");d.setAttribute("role","list");b.itens.forEach(i=>{const x=el("div","stat");x.setAttribute("role","listitem");x.append(el("b",null,String(i.n)),el("span",null,i.rotulo));d.append(x)});s.append(d)}  /* números grandes com o rótulo pequeno embaixo; quebra de linha se faltar espaço */
  else if(b.tipo==="contagem")s.append(el("p",null,b.n+" "+b.rotulo));
  else if(b.tipo==="texto"){const m=el("div","md");m.innerHTML=md(b.markdown);s.append(m)}
  else if(b.tipo==="links"){const u=el("ul");b.itens.forEach(i=>{const li=el("li"),a=el("a",null,i.rotulo);a.href=i.url;a.title=i.url;a.rel="noopener noreferrer";if(/^https?:\/\//.test(i.url))a.target="_blank";li.append(a);u.append(li)});s.append(u)}
  else s.append(lista(b.itens||[],b.compacta));
  return s}
function plAplica(){const p=$("#lateral"),btn=$("#plbtn"),tem=!!(PL&&PL.blocos.length);btn.hidden=!tem;if(!tem||CUR){p.hidden=true;return}
  const a=plAberto();p.hidden=!a;btn.setAttribute("aria-expanded",String(a));if(a)p.replaceChildren(...PL.blocos.map(blocoEl))}
async function painelLateral(){if(PLV!==VISAO){PL=null;plAplica();PLV=VISAO}const cfg=(visaoDe(VISAO)||{}).painel_lateral||Q.painel_lateral;if(!cfg){PL=null;plAplica();return}
  try{PL=await api("/api/painel?visao="+encodeURIComponent(VISAO))}catch(e){PL=null}plAplica()}
function plAlterna(){if(!PL)return;const n=!plAberto();plSalva(n);plAplica();if(!n)$("#plbtn").focus()}
$("#plbtn").onclick=plAlterna;
/* ---------- desenho ---------- */
const TOM={info:"i",aviso:"w",sucesso:"ok",perigo:"pe",neutro:"m"};
/* no detalhe, o que aparece como marcador editável não se repete entre os chips */
const marcExibe=()=>new Set(((Q.detalhe||{}).marcadores||[]).map(m=>m.exibe||m.campo));
function chips(c){const m=el("div","meta"),oc=marcExibe();(c._chips||[]).filter(x=>!(CUR&&(oc.has(x.campo)||((Q.detalhe||{}).sem_chips||[]).includes(x.campo)))).forEach(x=>m.append(chip(x.texto,{info:"i",aviso:"w",sucesso:"ok",perigo:"pe",neutro:"m"}[x.tom]||"")));return m}
/* movimento: transform/opacity, 120-200 ms; desligado em prefers-reduced-motion */
/* confirmação de ação: Enter confirma, Esc cancela; a trava ignora teclas por 350 ms depois de fechar, para o Esc/Enter do pop-up não fechar o detalhe nem acionar nada */
let LOCK=0;
function confirma(titulo,o){return new Promise(res=>{const d=$("#dc");$("#dct").textContent=titulo;
  const it=el("div","ci");it.append(el("small",null,o.rotuloItem||"Cartão"),el("strong",null,o.item||""));
  $("#dcb").replaceChildren(...(o.item?[it]:[]),...(o.texto?[el("p",null,o.texto)]:[]));
  $("#dcn").firstChild.textContent=(o.manter||"Manter como está")+" ";$("#dcs").firstChild.textContent=(o.ok||titulo)+" ";
  d.onclose=()=>{LOCK=Date.now()+350;res(d.returnValue==="ok")};d.returnValue="no";
  $("#dcs").onclick=()=>d.close("ok");$("#dcn").onclick=()=>d.close("no");d.showModal();$("#dcs").focus()})}
$("#skip").onclick=e=>{e.preventDefault();const t=$("#det").hidden?$("#board"):$("#det");t.tabIndex=-1;t.focus()};
const calmo=()=>matchMedia("(prefers-reduced-motion: reduce)").matches;
const trans=fn=>{if(!document.startViewTransition||calmo()||document.hidden)return Promise.resolve(fn());const v=document.startViewTransition(fn);v.ready.catch(()=>{});v.finished.catch(()=>{});return v.updateCallbackDone.catch(()=>{})};  /* devolve promessa: quem usa o DOM novo precisa esperar (a transição roda fn depois do próximo quadro) */
const IND=el("i","aba-ind");IND.setAttribute("aria-hidden","true");
const marcaAba=()=>{const on=$("#nav a.on");if(!on)return;IND.style.width=on.offsetWidth+"px";IND.style.transform="translateX("+on.offsetLeft+"px)"};
let PV="";const RASC={},SCR=[],RK={};  /* RK: atalhos do rascunho aberto (a aprovar, d editar, m comentar) */
const telas=()=>{$("#area").hidden=!!CUR;$("#board").hidden=!!CUR;$("#fb").hidden=!!CUR;$("#det").hidden=!CUR;plAplica()};
/* rascunho na tela de detalhe: ícones no topo (aprovar, editar); embaixo, comentário para pedir ajuste */
const ICO={editar:'<svg viewBox="0 0 24 24"><path d="M4 20h4L19 9l-4-4L4 16v4zM13.5 6.5l4 4"/></svg>',fechar:'<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  enviar:'<svg viewBox="0 0 24 24"><path d="M5 12l14-7-5 14-2-6-7-1z"/></svg>',ok:'<svg viewBox="0 0 24 24"><path d="M20 6L9 17l-5-5"/></svg>',desfazer:'<svg viewBox="0 0 24 24"><path d="M9 7L4 12l5 5M4 12h11a5 5 0 0 1 0 10h-2"/></svg>',ler:'<svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7"/></svg>'};
const icone=(k,titulo,fn)=>{const b=el("button","icon-button ghost");b.innerHTML=ICO[k];b.title=b.ariaLabel=titulo;b.onclick=fn;return b};
/* vários rascunhos: um bloco por rascunho, em sequência; os atalhos a/d/m valem para o primeiro com OK pendente */
const leituraRasc=async(c,k)=>RASC[c.id+"#"+k]||(RASC[c.id+"#"+k]=await api("/api/rascunho?id="+encodeURIComponent(c.id)+"&i="+k));
async function rascunho(c,box){RK.a=RK.d=RK.m=null;let x;try{x=await leituraRasc(c,0)}catch(e){box.textContent=e.message;return}
  const n=x.nomes.length,foco=Math.max(0,x.pendentes.indexOf(true));
  box.classList.remove("rasc-varios");
  if(n<2){rascunhoUm(c,box,0,{foco:0,varios:false,volta:()=>rascunho(achar(c.id)||c,box)});return}
  box.classList.add("rasc-varios");
  box.replaceChildren(...x.nomes.map((nome,k)=>{const b=el("div","rasc-item rasc");b.dataset.rascunho=nome;rascunhoUm(c,b,k,{foco,nome:nome.replace(/\.md$/,""),varios:true,volta:()=>rascunho(achar(c.id)||c,box)});return b}))}
async function rascunhoUm(c,box,ix,{foco,nome,varios,volta}){const corpo=el("div","draft-body"),ac=el("div","draft-actions"),topo=el("div","rh ics");box.replaceChildren(topo,corpo,ac);corpo.textContent="Carregando rascunho…";
  const op=async(o,extra)=>{try{const x=await post("/api/rascunho",Object.assign({id:c.id,i:ix,op:o},extra));if(o==="salvar")saida(x.saida,"Rascunho salvo");delete RASC[c.id+"#"+ix];
      if(o==="salvar")mostra();else{await load();volta()}}catch(e){aviso("erro",e.message)}};  /* aprovar/ajustar: o rascunho fica e mostra o status ("✓ ajustar — …") que o recarregamento mostraria */
  const sp=()=>el("span","sp");
  const mostra=async()=>{let x;try{x=await leituraRasc(c,ix)}catch(e){corpo.textContent=e.message;return}
    const m=el("div","md");m.innerHTML=md(x.corpo);corpo.replaceChildren(m);
    const ap=el("button","ok-btn");ap.innerHTML=ICO.ok+"<span>Aprovar</span>";ap.onclick=async()=>{if(await confirma("Aprovar rascunho",{item:campo(c,Q.cartao.titulo).split(/ \(|[:;]| [—–] /)[0],rotuloItem:"Rascunho do cartão",texto:"O rascunho será marcado como aprovado.",manter:"Não aprovar",ok:"Aprovar rascunho"}))op("aprovar")};
    const aprovado=varios?(x.pendente?"":x.status||"decidido"):c.rascunho_status||"",pend=x.pendente&&!aprovado;  /* rascunho_status (adaptador): já aprovado; o status ocupa o lugar do botão */
    topo.replaceChildren(el("b",null,varios?nome:"Rascunho"),sp(),...(aprovado?[chip("✓ "+aprovado,"ok")]:pend?[ap]:[]),icone("editar","Editar o texto (d)",edita));if(ix===foco){RK.a=pend?()=>ap.click():null;RK.d=edita}
    const cm=el("textarea","cm");cm.rows=2;cm.placeholder="Comentário: o que ajustar? (m foca · Cmd/Ctrl+Enter envia)";
    const env=icone("enviar","Enviar o comentário e pedir ajuste",()=>{if(cm.value.trim())op("ajustar",{obs:cm.value})});env.disabled=true;
    cm.oninput=()=>{env.disabled=!cm.value.trim()};cm.onkeydown=e=>{if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)&&cm.value.trim()){e.preventDefault();op("ajustar",{obs:cm.value})}};
    const st=el("div","st-lin");if(!pend&&!aprovado)st.append(chip("✓ "+(x.status||"decidido"),"ok"));
    if(ix===foco)RK.m=()=>cm.focus();ac.replaceChildren(...(pend||aprovado?[]:[st]),cm,env)};
  const edita=()=>{const x=RASC[c.id+"#"+ix],ta=el("textarea","ed");ta.value=x.corpo;corpo.replaceChildren(ta);ta.focus();if(ix===foco)RK.a=RK.d=RK.m=null;topo.replaceChildren(el("b",null,varios?"Editando "+nome:"Editando"),sp());
    const sv=el("button","primary","Salvar"),cn=el("button",null,"Cancelar");sv.onclick=()=>op("salvar",{corpo:ta.value});cn.onclick=mostra;ta.onkeydown=e=>{if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)){e.preventDefault();sv.click()}};ac.replaceChildren(sp(),cn,sv)};
  mostra()}
function cardEl(c){const b=(Q.cartao.borda||{}),tom=(b.tons||{})[campo(c,b.campo)],d=el("div","card"+(tom?" t-"+tom:"")+(CUR===c.id?" sel":""));
  d.dataset.id=c.id;d.tabIndex=0;d.append(chips(c));const t=el("div","tit",campo(c,Q.cartao.titulo));t.title=t.textContent;d.append(t);d.setAttribute("role","button");d.setAttribute("aria-label",t.textContent+(tom&&ROT_TOM[tom]?" ("+ROT_TOM[tom]+")":""));if(tom&&ROT_TOM[tom])t.title=t.textContent+" · "+ROT_TOM[tom];
  (Q.cartao.extra||[]).forEach(k=>{if(campo(c,k)){const e=el("div","blocked"+(c[k+"_tom"]==="aviso"?" j":""));e.innerHTML=md.inl(campo(c,k));d.append(e)}});
  if(Q.coluna&&Q.coluna.mover){d.draggable=true;d.ondragstart=e=>e.dataTransfer.setData("text/plain",c.id)}
  d.onclick=()=>abrir(c.id);d.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();abrir(c.id)}};return d}
const LARG={normal:"",media:"med",larga:"lg",total:"lg xl"};  /* largura da coluna: 360 px, 560, 780, 1000 */
/* tema: auto (sistema) → claro → escuro; guardado só neste navegador */
const TEMAS=[["auto","Tema: auto"],["light","Tema: claro"],["dark","Tema: escuro"]];
const temaAtual=()=>{try{const t=localStorage.getItem("tema");return t==="light"||t==="dark"?t:"auto"}catch(e){return"auto"}};
function iniciaTema(){const b=$("#tema");b.textContent=(TEMAS.find(x=>x[0]===temaAtual())||TEMAS[0])[1];
  b.onclick=()=>{const n=TEMAS[(TEMAS.findIndex(x=>x[0]===temaAtual())+1)%3][0];
    try{n==="auto"?localStorage.removeItem("tema"):localStorage.setItem("tema",n)}catch(e){}
    n==="auto"?delete document.documentElement.dataset.theme:document.documentElement.dataset.theme=n;b.textContent=TEMAS.find(x=>x[0]===n)[1]}}
iniciaTema();
const vazioDe=()=>((Q.filtros||[]).some(k=>FIL[k])||$("#q").value)?"Nenhum cartão com estes filtros. Limpe-os para ver tudo.":(Q.novo&&Q.teclado?"Nenhum cartão aqui. Pressione n para criar um.":"Nenhum cartão aqui.");
function secao(titulo,n,nos,larg){const s=el("section","col"+(LARG[larg]?" "+LARG[larg]:"")),h=el("h2",null,titulo+" ");h.append(el("small",null,n));
  const l=el("div","lista");nos.forEach(x=>l.append(x));if(!nos.length)l.append(el("p","vazio",vazioDe()));s.append(h,l);return s}
function tabela(t){if(!t)return[el("p","vazio","Carregando…")];const tb=el("table","table"),hr=el("tr");(t.colunas||[]).forEach(x=>hr.append(el("th",null,x)));
  const th=el("thead");th.append(hr);const bd=el("tbody");
  (t.linhas||[]).forEach(l=>{const r=el("tr");l.forEach(cel=>{const td=el("td");[].concat(cel).forEach(x=>{if(typeof x==="string")td.append(x);else{const e=chip(x.texto,{info:"i",aviso:"w",sucesso:"ok",perigo:"pe",neutro:"m"}[x.tom]||"");if(x.dica)e.title=x.dica;td.append(e)}});r.append(td)});bd.append(r)});
  tb.append(th,bd);return[tb]}
function render(){
  const v=visaoDe(VISAO),b=$("#board"),cs=EST.cartoes.filter(busca),tipo=v.tipo||"lista";
  document.title=Q.nome+" · "+(CUR?"Cartão":v.titulo||VISAO);
  $("#nav").replaceChildren(IND,...vNomes().map(k=>{const a=el("a",k===VISAO?"on":"",visaoDe(k).titulo||k),ix=vNomes().indexOf(k);if(Q.teclado&&ix<9)a.append(" ",el("kbd",null,String(ix+1)));a.href=PREFIXO+"/"+k;a.onclick=e=>{e.preventDefault();irVisao(k)};return a}),
    ...(Q.novo?[(()=>{const n=el("button",null,Q.novo.botao||"+ Novo");if(Q.teclado)n.append(" ",el("kbd",null,"n"));n.onclick=novo;return n})()]:[]),
    ...(Q.desfazer?[icone("desfazer","Desfazer a última alteração (z)",desfazer)]:[]));marcaAba();
  telas();indicadores();if(CUR)return;
  const prev=!b.hidden&&PV===VISAO&&!calmo()?new Map([...b.querySelectorAll(".card")].map(c=>[c.dataset.id,c.getBoundingClientRect()])):null;PV=VISAO;
  const antes=SCR.length?SCR.splice(0):[...b.querySelectorAll(".lista")].map(l=>l.scrollTop);b.replaceChildren();b.className=tipo==="colunas"?"":"lst";
  if(tipo==="colunas"){const co=v.coluna||Q.coluna;Object.entries(co.valores).forEach(([val,tit])=>{
      const itens=cs.filter(c=>campo(c,co.campo)===val),s=secao(tit,itens.length,itens.length?itens.map(cardEl):[el("div","vazio","Nada aqui.")],v.largura||"normal");
      if(co.mover){s.ondragover=e=>{e.preventDefault();s.classList.add("over")};s.ondragleave=()=>s.classList.remove("over");
        s.ondrop=async e=>{e.preventDefault();s.classList.remove("over");const id=e.dataTransfer.getData("text/plain");
          try{saida((await acao(co.mover,{id,para:val})).saida,"ok");await load()}catch(er){aviso("erro",er.message)}}}
      b.append(s)})}
  else if(tipo==="tabela"){const sec=Array.isArray(v.tabela)?v.tabela:[{tabela:v.tabela,titulo:v.titulo||VISAO,descricao:v.descricao}];  /* várias tabelas na mesma aba: uma seção cada */
    b.className="lst stack";sec.forEach(x=>b.append(secao(x.titulo,"",[...(x.descricao?[el("p","mut dd",x.descricao)]:[]),...tabela((EST.tabelas||{})[x.tabela])],v.largura||"total")))}
  else{const nos=[];if(v.descricao)nos.push(el("p","mut dd",v.descricao));nos.push(resumo([cs.length,"cartões"]));
    if(!cs.length)nos.push(el("p","vazio","Nada aqui com esses filtros."));
    let g=null;cs.forEach(c=>{if(v.agrupar&&campo(c,v.agrupar)!==g){g=campo(c,v.agrupar);nos.push(el("h3","g",g))}nos.push(cardEl(c))});
    b.append(secao(v.titulo||VISAO,cs.length,nos,v.largura||"larga"))}
  [...b.querySelectorAll(".lista")].forEach((l,i)=>{if(antes[i])l.scrollTop=antes[i]});
  if(prev)b.querySelectorAll(".card").forEach(c=>{const o=prev.get(c.dataset.id);if(!o)return;const n=c.getBoundingClientRect(),dx=o.left-n.left,dy=o.top-n.top;
    if((dx||dy)&&Math.abs(dx)<2000&&Math.abs(dy)<2000)c.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:"none"}],{duration:160,easing:"ease-out"})});
  filtros()}
function filtros(){const box=$("#filtros");if(box.dataset.v===VISAO&&box.children.length)return;box.dataset.v=VISAO;
  box.replaceChildren(...(Q.filtros||[]).map(k=>{const l=el("label","f",k[0].toUpperCase()+k.slice(1)),s=el("select");
    const ops=[...new Set(EST.cartoes.map(c=>campo(c,k)).filter(Boolean))].sort();
    const def=((Q.painel||{}).campos||[]).find(f=>f.campo===k),rot=new Map(def&&def.opcoes?opcoes(def):[]);  /* rótulo legível quando o campo editável do painel declara "opcoes" */
    s.append(new Option("Todos",""),...ops.map(o=>new Option(rot.get(o)||o,o)));s.value=FIL[k]||"";s.onchange=()=>{FIL[k]=s.value;lim();load();empurra(true);s.blur()};  /* solta o foco: com o select focado as teclas de atalho não funcionam */l.append(s);return l}));lim()}
const lim=()=>{const n=(Q.filtros||[]).filter(k=>FIL[k]).length;$("#lfil").hidden=!n;$("#lfil").textContent="Limpar filtros"+(n?" ("+n+")":"");$("#bfil").textContent="Filtros"+(n?" · "+n:"")};
/* rodapé: widgets escolhidos pelo quadro ("rodape" no quadro.json); os que não têm dado somem sozinhos */
/* cor da barra de consumo = status: pela projeção até o reinício (ritmo) quando existe; sem projeção, pelo % atual. r ≥ 100 (esgota), w ≥ 80 */
const ROT_ST={"s-ok":"ok","s-w":"atenção","s-r":"esgota"},ROT_TOM={perigo:"alerta",aviso:"atenção",neutro:"normal"};
const statusConsumo=i=>{const p=i.ritmo!=null?i.ritmo:i.valor;return p>=100?"s-r":p>=80?"s-w":"s-ok"};
/* atalhos por projeto (quadro.json "atalhos"): tipos abrir, filtro, visao, acao, url; o núcleo já recusou teclas reservadas ou repetidas */
const GLOBAIS=new Set([..."/?jknza123456789p"]);
const PROJ=()=>new Map((Q.atalhos||[]).filter(a=>!GLOBAIS.has(a.tecla)).map(a=>[a.tecla,a]));
function aplicarFiltro(f){if(CUR)fechar({nopush:true});limpaFiltros();Object.assign(FIL,f);load().then(()=>{filtros();empurra(false)})}
const limpaFiltros=()=>{(Q.filtros||[]).forEach(k=>delete FIL[k]);$("#filtros").dataset.v="";lim()};  /* atalhos de abrir/visão partem de uma lista sem filtros (só "filtro" os define) */
const TIPOS={abrir:a=>{limpaFiltros();abrir(a.alvo)},filtro:a=>aplicarFiltro(a.alvo),visao:a=>irVisao(a.alvo),
  acao:async a=>{if(!await confirma(a.rotulo||a.alvo,{texto:"Executar esta ação agora?",manter:"Não executar",ok:"Executar"}))return;try{saida((await acao(a.alvo,{})).saida,a.rotulo||"ok");await load()}catch(e){aviso("erro",e.message)}},url:a=>window.open(a.alvo,"_blank","noopener")};
/* aguarda aprovação: o adaptador pode marcar "rascunho_pendente" ("1"/"0": rascunho ainda sem OK e cartão em andamento); sem o campo, vale ter rascunho */
const aguardaOK=c=>"rascunho_pendente" in c?c.rascunho_pendente==="1":temRascunho(c);
/* a: vai ao bloco Aprovações do painel lateral (abre o painel se estiver fechado); sem pendência, só avisa. Não há pop-up nem botão no topo. */
function aprovacoes(){if(!Q.aprovacao||CUR)return;
  const blocos=PL?PL.blocos.some(b=>b.tipo==="aprovacoes"):false;
  if(!blocos){aviso("ok","Nenhuma aprovação pendente nesta aba.");return}
  if(!plAberto()){plSalva(true);plAplica()}const t=$("#lateral").querySelector('[data-tipo="aprovacoes"] button');if(t){t.focus();t.scrollIntoView({block:"nearest"})}}
const RODAPE=["progresso","medidor","resumo","mensagem","atalhos","servidor"];
const RSM=$("#rsm"),RMSG=$("#rod-msg"),RCT=$("#rod-ct"),RDK=$("#rod-dk"),RSRV=$("#rod-srv"),PROG=$("#prog"),CNS=$("#cns");
let ONLINE=true;
function indicadores(){const ind=EST.indicadores||[],txt=[];PROG.replaceChildren();CNS.replaceChildren();
  ind.forEach(i=>{
    if(i.tipo==="progresso"){const bar=el("div","bar"),b=el("i");b.style.width=(i.total?i.valor*100/i.total:0)+"%";bar.append(b);
      PROG.append(el("strong",null,i.rotulo),bar,...(i.texto?[el("span",i.tom==="perigo"?"atr":null,i.texto)]:[]));if(i.dica)bar.title=i.dica}
    else if(i.tipo==="medidor"){const d=el("div","meter"),l=el("div","l"),v=el("span","v",i.valor+"%");l.append(el("span",null,i.rotulo),v);
      const st=statusConsumo(i),tr=el("div","tr"),f=el("i",st);v.className="v "+st;v.textContent=i.valor+"% · "+ROT_ST[st];f.style.width=Math.min(i.valor,100)+"%";tr.append(f);
      if(i.ritmo!=null){const u=el("u");u.style.left=Math.min(i.ritmo,100)+"%";tr.append(u)}d.append(l,tr);if(i.dica)d.title=i.dica;CNS.append(d)}
    else txt.push(el("p",null,i.rotulo+(i.valor!=null?": "+i.valor:"")))});
  $("#rsp").replaceChildren(...txt);if(!txt.length)resumo_(false);
  {const tot=EST.cartoes.length,n=EST.cartoes.filter(busca).length;RCT.textContent=tot?(n===tot?tot+" cartões":n+" de "+tot+" cartões"):"";RCT.title=n===tot?"Cartões desta aba (nenhum escondido pela busca)":"Cartões que casam com a busca, entre os "+tot+" desta aba"}
  RDK.textContent="/ busca"+(Q.teclado?" · ? atalhos":"");RSRV.textContent=(ONLINE?"● ":"○ offline · ")+location.host;RSRV.className="srv"+(ONLINE?"":" off");
  const W={progresso:[PROG],medidor:[CNS],resumo:[RSM],contagem:[RCT],mensagem:[RMSG],atalhos:[RDK],servidor:[RSRV]};
  const quer=Q.rodape||RODAPE,nos=quer.flatMap(k=>W[k]||[]);
  RSM.hidden=!txt.length;
  const vazio=n=>n===PROG||n===CNS?!n.children.length:n===RCT?!RCT.textContent:false;
  $("#rod").replaceChildren(...nos.filter(n=>!vazio(n)),...(quer.includes("mensagem")?[]:[RMSG]));RMSG.hidden=!quer.includes("mensagem")}
function atalhos(){const g=(t,l)=>{const d=el("div");d.append(el("h4",null,t));const u=el("ul");l.forEach(([k,x])=>{const li=el("li");const kb=el("kbd",null,k);li.append(kb," "+x);u.append(li)});d.append(u);return d};
  const w=el("div");w.append(g("Global",[["/","busca"],["?","esta lista"],["Esc","fecha"],["1-9","abas"],...(Q.aprovacao?[["a","vai às aprovações pendentes (painel lateral)"]]:[])].concat(Q.novo?[["n","novo"]]:[],Q.desfazer?[["z","desfaz"]]:[])),
    g("Lista",[["j / k","cartão anterior / seguinte"],["Enter","abre"]]),g("Detalhe",[["j / k","cartão anterior / seguinte"],["Esc / Backspace","volta à lista"],...(Q.painel&&(Q.painel.botoes||[]).some(b=>b.tecla)?[["letra no botão","abre a confirmação da ação"]]:[]),["a","aprova o rascunho (abre a confirmação)"],["d","edita o rascunho (Cmd/Ctrl+Enter salva)"],["m","vai ao comentário (Cmd/Ctrl+Enter envia)"]]),...((Q.atalhos||[]).length?[g("Deste projeto",Q.atalhos.map(a=>[a.tecla,a.rotulo||a.tipo+" "+(typeof a.alvo==="string"?a.alvo:Object.values(a.alvo).join(", "))]))]:[]));caixa("Atalhos",w)}
const resumo_=v=>{const p=$("#rsp");p.hidden=!v;RSM.setAttribute("aria-expanded",v);
  if(v){const r=RSM.getBoundingClientRect();p.style.bottom=(innerHeight-r.top+6)+"px";p.style.left=Math.max(8,Math.min(r.left,innerWidth-p.offsetWidth-8))+"px"}};
$("#rsm").onclick=e=>{e.stopPropagation();resumo_($("#rsp").hidden)};
document.addEventListener("click",e=>{if(!$("#rsp").contains(e.target))resumo_(false)});
/* ---------- painel do cartão ---------- */
async function abrir(id,opt){flush();CUR=id;RK.a=RK.d=RK.m=null;let c=achar(id);
  if(!c){try{c=(await api("/api/state")).cartoes.find(x=>x.id===id)}catch(e){}}
  if(!c){CUR=null;return}
  if(!SCR.length&&!$("#board").hidden)SCR.push(...[...$("#board").querySelectorAll(".lista")].map(l=>l.scrollTop));
  if(!(opt&&opt.nopush))empurra(!!(opt&&opt.trocar));
  await trans(()=>{telas();montaPainel(c)});  /* sem esperar, o texto podia chegar antes de #pdet existir e a página ficava em branco ao recarregar */
  try{const d=await api("/api/detalhe?id="+encodeURIComponent(id));if(CUR!==id||!$("#pdet"))return;if(d.detalhe)$("#pdet").innerHTML=md(d.detalhe);else $("#pdet").remove()}  /* sem detalhe e com rascunho: o bloco do rascunho já é o conteúdo */
  catch(e){if(CUR===id)$("#pdet").replaceChildren(el("p","mut","Não consegui ler os detalhes: "+e.message))}
  render()}
/* opções de um select: lista de valores, {de: campo} (valores distintos) ou {valor: rótulo} */
function opcoes(f){const o=f.opcoes;if(Array.isArray(o))return o.map(v=>[String(v),String(v)]);
  if(Object.keys(o).length===1&&o.de){const v=(EST.opcoes||{})[o.de]||[...new Set(EST.cartoes.map(k=>campo(k,o.de)))].sort();return v.map(x=>[String(x),String(x)])}
  return Object.entries(o)}
/* controle de um campo editável do cartão (esquerda, marcadores da lateral ou conteúdo principal): grava sozinho */
function campoCtl(c,f){const l=el("label","f",f.rotulo);let i;
  if(f.tipo==="select"){i=el("select");opcoes(f).forEach(([v,r])=>i.append(new Option(r,v)))}
  else{i=el(f.tipo==="longo"?"textarea":"input");if(f.tipo==="longo")i.rows=3;if(f.tipo==="data")i.type="date"}
  i.dataset.campo=f.campo;i.value=campo(c,f.campo);
  const grava=()=>{clearTimeout(pend[f.campo]);delete pend[f.campo];salvar(f.campo,i.value.trim())};
  if(i.tagName==="SELECT"||f.tipo==="data")i.onchange=grava;else{i.oninput=()=>{clearTimeout(pend[f.campo]);pend[f.campo]=setTimeout(grava,700);stat("Editando…")};i.onblur=()=>{if(pend[f.campo])grava()}}
  l.append(i);return l}
/* marcadores do detalhe (centro): pílulas coloridas que são campos editáveis; o <select> invisível cobre a pílula e abre a lista ao clicar */
function marcadores(c){const w=el("div","marcadores"),campos=c._campos||(Q.painel||{}).campos||[];
  ((Q.detalhe||{}).marcadores||[]).forEach(m=>{const f=campos.find(x=>x.campo===m.campo);if(!f)return;
    const val=campo(c,m.campo),txt=campo(c,m.exibe||m.campo)||"—",tom=TOM[campo(c,m.tom||"")]||"m",nome=m.rotulo||f.rotulo||m.campo;
    const l=el("label","mk "+tom),t=el("span",null,txt),s=el("select");l.title=nome+": "+(m.rotulos&&m.rotulos[val]||txt);s.setAttribute("aria-label",nome);s.dataset.campo=m.campo;
    opcoes(f).forEach(([v,r])=>s.append(new Option(m.rotulos&&m.rotulos[v]||r,v)));s.value=val;
    s.onchange=()=>salvar(m.campo,s.value);l.append(el("small",null,nome),t,el("i","car","▾"),s);w.append(l)});
  return w}
const ROT_BLOCO={copiar:"Identificador",marcadores:"Marcadores",prazos:"Prazos e evento",links:"Links e arquivos",relacionados:"Relacionados",buscar:"Ligar a outra tarefa",historico:"Histórico",texto:"Instruções"};
/* coluna direita do detalhe: pilha de blocos (ações, marcadores, prazos, links, relacionados, busca, histórico); bloco sem dado some */
function detalheLateral(c){const D=Q.detalhe;if(!D||!D.lateral)return;const R=$("#dtr"),nos=[],camposDe=c._campos||(Q.painel||{}).campos||[];
  const data=v=>/^\d{4}-\d\d-\d\d$/.test(v)?v.slice(8)+"/"+v.slice(5,7)+"/"+v.slice(0,4):v;
  D.lateral.forEach((b,i)=>{if(b.tipo==="acoes"){nos.push($("#dta"));return}
    const s=el("section","side-block"),h=el("h3",null,b.titulo||ROT_BLOCO[b.tipo]);h.id="db-"+i;s.setAttribute("aria-labelledby",h.id);s.dataset.tipo=b.tipo;s.append(h);let ok=true;
    const lista=its=>{const u=el("ul");its.forEach(x=>{const li=el("li"),t=x.id?el("button"):el("span");t.append(x.titulo);if(x.sub)t.append(el("span","sub",x.sub));if(x.id)t.onclick=()=>abrir(x.id,{trocar:true});li.append(t);u.append(li)});return u};
    if(b.tipo==="copiar"){const v=String(campo(c,b.campo)||"");ok=!!v;if(ok){const w=el("div","copiar"),t=el("code",null,v),bt=el("button","copiar-bt","⧉");bt.type="button";bt.title="Copiar "+v;bt.setAttribute("aria-label","Copiar "+v);
      bt.onclick=async()=>{try{await navigator.clipboard.writeText(v);bt.textContent="✓";setTimeout(()=>bt.textContent="⧉",1500)}catch(e){const r=document.createRange();r.selectNodeContents(t);const sel=getSelection();sel.removeAllRanges();sel.addRange(r);bt.textContent="!";setTimeout(()=>bt.textContent="⧉",1500)}};w.append(t,bt);s.append(w)}}
    else if(b.tipo==="marcadores"){camposDe.filter(f=>b.campos.includes(f.campo)).forEach(f=>s.append(campoCtl(c,f)));ok=s.querySelector("[data-campo]")!=null}
    else if(b.tipo==="prazos"){const v=campo(c,b.campo||"data");ok=!!v;if(ok){const d=el("dl");d.append(el("dt",null,"Data"),el("dd",null,data(v)));if(b.agenda!=="")d.append(el("dt",null,"Evento"),el("dd",null,campo(c,b.agenda||"agenda")?"no Calendar ✓":"⚠ sem evento"));s.append(d)}}
    else if(b.tipo==="links"){const u=el("ul");b.itens.forEach(x=>{if(x.lista){campo(c,x.lista).split(" || ").forEach(par=>{const k=par.indexOf("::"),rot=k>0?par.slice(0,k).trim():"Link",url=(k>0?par.slice(k+2):par).trim();if(!/^https?:\/\//.test(url))return;const li=el("li"),a=el("a",null,rot);a.href=url;a.title=url;a.rel="noopener noreferrer";a.target="_blank";li.append(a);u.append(li)});return}const v=campo(c,x.campo);if(!v)return;const li=el("li");let t;
        if(/^https?:\/\//.test(v)){t=el("a",null,x.rotulo);t.href=v;t.title=v;t.rel="noopener noreferrer";t.target="_blank"}else{t=el("span",null,x.rotulo+": "+v.split("/").pop());t.title=v}li.append(t);u.append(li)});ok=u.children.length>0;s.append(u)}  /* caminho de arquivo nunca vira link: só o nome */
    else if(b.tipo==="relacionados"){const dep=EST.cartoes.find(x=>x.id===campo(c,b.campo)),inv=EST.cartoes.filter(x=>campo(x,b.campo)===c.id),its=[];
      if(dep)its.push({id:dep.id,titulo:campo(dep,Q.cartao.titulo),sub:"depende de"});inv.forEach(x=>its.push({id:x.id,titulo:campo(x,Q.cartao.titulo),sub:"depende desta"}));ok=its.length>0;s.append(lista(its))}
    else if(b.tipo==="buscar"){const q=el("input");q.type="search";q.placeholder="Pesquisar tarefa";q.setAttribute("aria-label","Pesquisar tarefa para ligar");const r=el("ul");
      q.oninput=()=>{const t=q.value.toLowerCase().trim();r.replaceChildren();if(!t)return;EST.cartoes.filter(x=>x.id!==c.id&&(campo(x,Q.cartao.titulo)+" "+x.id).toLowerCase().includes(t)).slice(0,6).forEach(x=>{
        const li=el("li"),bt=el("button",null,campo(x,Q.cartao.titulo).slice(0,60));bt.title="Ligar: "+c.id+" depende de "+x.id;bt.onclick=async()=>{if(await confirma("Ligar tarefas",{item:campo(x,Q.cartao.titulo).slice(0,60),rotuloItem:"Esta tarefa passa a depender de",texto:"Pode ser desfeito (z).",manter:"Não ligar",ok:"Ligar"}))salvar(b.campo,x.id)};li.append(bt);r.append(li)})};
      s.append(q,r)}
    else if(b.tipo==="historico"){ok=false;api("/api/historico?id="+encodeURIComponent(c.id)+"&limite="+(b.limite||8)).then(x=>{if(CUR!==c.id||!(x.itens||[]).length)return;s.append(lista(x.itens.map(i=>({titulo:i.texto,sub:i.quando}))));s.hidden=false}).catch(()=>{});s.hidden=true;ok=true}
    else if(b.tipo==="texto"){const m=el("div","md");m.innerHTML=md(b.markdown);s.append(m)}
    if(ok)nos.push(s)});
  R.replaceChildren(...nos)}
function montaPainel(c){const P=Q.painel||{},h=$("#dth"),L=$("#dtl"),C=$("#dtc");
  const v=el("button","ghost","← Voltar ");v.title="Voltar (Esc)";v.append(el("kbd",null,"Esc"));v.onclick=()=>fechar();
  const t=el("h2",null,campo(c,Q.cartao.titulo).split(/ \(|[:;]| [—–] /)[0]),s=el("span");s.id="ps";h.replaceChildren(v,t,s);
  L.replaceChildren();
  const D=Q.detalhe||{},marc=new Set([...(D.lateral||[]).filter(b=>b.tipo==="marcadores").flatMap(b=>b.campos),...(D.marcadores||[]).map(m=>m.campo)]),fora=new Set([...marc,...(D.principal?[D.principal]:[]),...(D.abaixo?[D.abaixo]:[])]);
  (c._campos||P.campos||[]).filter(f=>!fora.has(f.campo)).forEach(f=>L.append(campoCtl(c,f)));
  const pf=D.principal&&(c._campos||P.campos||[]).find(f=>f.campo===D.principal),pr=pf?campoCtl(c,pf):null;if(pr)pr.classList.add("principal");
  const lin=el("div","pn-lin");lin.append(chips(c));
  const det=el("div","md");det.id="pdet",rs=el("section","rasc");rs.id="rasc";const mk=marcadores(c);const af=D.abaixo&&(c._campos||P.campos||[]).find(f=>f.campo===D.abaixo),ab=af?campoCtl(c,af):null;C.replaceChildren(...(pr?[pr]:[]),...(mk.children.length?[mk]:[]),lin,det,...(ab?[ab]:[]),...(temRascunho(c)?[rs]:[]));if(temRascunho(c)){rascunho(c,rs);if(new URLSearchParams(location.search).get("rascunho"))setTimeout(()=>rs.scrollIntoView({block:"start"}),400)}  /* ?rascunho=1: abre já no rascunho */
  montaBotoes(c,$("#dta"));detalheLateral(c);alturaTitulo()}
const alturaTitulo=()=>{const d=$("#det");d.style.setProperty("--ht",$("#dth").offsetHeight+"px")};  /* painéis laterais grudam logo abaixo da barra de título */
addEventListener("resize",()=>{if(CUR)alturaTitulo()});
function syncPainel(){const c=achar(CUR);if(!c)return;const foco=document.activeElement,editando=$("#det").contains(foco)&&/INPUT|TEXTAREA/.test(foco.tagName);
  if(!editando)$("#det").querySelectorAll("[data-campo]").forEach(i=>{i.value=campo(c,i.dataset.campo)});
  const m=$("#det .meta");if(m)m.replaceWith(chips(c));const mk=$("#det .marcadores");if(mk)mk.replaceWith(marcadores(c));
  if(!editando)montaBotoes(c,$("#dta"))}
const temRascunho=c=>!!(Q.aprovacao&&campo(c,Q.aprovacao.campo));
function montaBotoes(c,f){f.replaceChildren(...(c._botoes||[]).map(bt=>{const e=el("button",bt.estilo||"",bt.rotulo);if(bt.tecla){e.dataset.tecla=bt.tecla;e.setAttribute("aria-keyshortcuts",bt.tecla);if(Q.teclado)e.append(" ",el("kbd",null,bt.tecla))}
  e.onclick=async()=>{if(!await confirma(bt.rotulo,{item:campo(c,Q.cartao.titulo).split(/ \(|[:;]| [—–] /)[0],texto:bt.confirmar,manter:bt.manter,ok:bt.ok}))return;flush();try{saida((await acao(bt.acao,bt.dados)).saida,"ok");await load()}catch(er){aviso("erro",er.message)}};return e}))}
const stat=t=>{const s=$("#ps");if(s)s.textContent=t};
async function salvar(k,valor){const id=CUR;stat("Salvando…");try{await acao(Q.painel.salvar,{id,campo:k,valor});stat("Salvo ✓");await load(true)}catch(e){stat("Erro: "+e.message);aviso("erro",e.message)}}
function flush(){Object.keys(pend).forEach(k=>{clearTimeout(pend[k]);const i=$('#det [data-campo="'+k+'"]');delete pend[k];if(i&&CUR)salvar(k,i.value.trim())})}
function fechar(opt){flush();CUR=null;if(!(opt&&opt.nopush))empurra(false);trans(render)}
/* ---------- navegação, novo cartão, atualização ---------- */
async function desfazer(){try{const r=await post("/api/desfazer",{});aviso("ok",(r.saida||"Desfeito").split("\n")[0].slice(0,140),{acao:{rotulo:"Refazer",fn:refazer},...(r.saida&&r.saida.includes("\n")?{detalhe:r.saida}:{})});await load()}catch(e){aviso("erro",e.message)}}
async function refazer(){try{const r=await post("/api/refazer",{});aviso("ok",(r.saida||"Refeito").split("\n")[0].slice(0,140),{acao:{rotulo:"Desfazer",fn:desfazer}});await load()}catch(e){aviso("erro",e.message)}}
function irVisao(k){if(CUR)fechar({nopush:true});limpaFiltros();VISAO=k;empurra(false);load()}
function novo(){const N=Q.novo;$("#dnt").textContent=N.rotulo||"Novo";const b=$("#dnb");b.replaceChildren();
  (N.campos||[]).forEach(f=>{const l=el("label","f",f.rotulo);let i;
    if(f.tipo==="select"){i=el("select");opcoes(f).forEach(([v,r])=>i.append(new Option(r,v)))}
    else{i=el(f.tipo==="longo"?"textarea":"input");if(f.tipo==="longo")i.rows=3}
    i.dataset.campo=f.campo;l.append(i);b.append(l)});
  $("#dn").dataset.guard="#dnb textarea";$("#dn").showModal();const p=b.querySelector("textarea,input");if(p)p.focus()}
$("#nc").onclick=()=>$("#dn").close();
$("#ns").onclick=async()=>{const d={};$("#dnb").querySelectorAll("[data-campo]").forEach(i=>{d[i.dataset.campo]=i.value.trim()});
  try{const r=await acao(Q.novo.acao,d);$("#dn").close();await load();saida(r.saida,"Criado");if(r.id)abrir(r.id)}catch(e){aviso("erro",e.message)}};
$("#q").oninput=()=>render();$("#lfil").onclick=()=>{(Q.filtros||[]).forEach(k=>delete FIL[k]);$("#filtros").dataset.v="";lim();load();empurra(true)};
$("#bfil").onclick=()=>{const v=!$("#fb").classList.contains("aberto");$("#fb").classList.toggle("aberto",v);$("#bfil").setAttribute("aria-expanded",v)};
document.addEventListener("keydown",e=>{
  if(Date.now()<LOCK){e.preventDefault();return}
  if(e.key==="Escape"&&!$("#rsp").hidden){resumo_(false);return}
  if(e.key==="Escape"&&/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)&&!document.querySelector("dialog[open]")){document.activeElement.blur();return}
  if(e.key==="Escape"&&!document.querySelector("dialog[open]")){if(CUR)fechar();else if($("#fb").classList.contains("aberto"))$("#bfil").click()}
  const digitando=/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)||document.querySelector("dialog[open]");
  if(e.key==="/"&&!digitando){e.preventDefault();$("#q").focus()}
  if(!Q.teclado||digitando||e.ctrlKey||e.metaKey||e.altKey)return;
  if(CUR){const f=RK[{a:"a",d:"d",m:"m"}[e.key]];if(f){e.preventDefault();f();return}}  /* rascunho aberto: a aprova (abre a confirmação), d edita, m vai ao comentário */
  const pa=PROJ().get(e.key);if(pa&&Q.teclado){e.preventDefault();TIPOS[pa.tipo](pa);return}
  if(e.key==="a"&&Q.aprovacao){e.preventDefault();aprovacoes();return}
  if(e.key==="p"&&!CUR&&PL){e.preventDefault();plAlterna();return}
  /* teclas de ação (quadro.json painel.botoes[].tecla) só abrem a confirmação; nenhuma ação roda sem Enter no pop-up */
  if(CUR){const b=[...$("#dta").children].find(x=>x.dataset.tecla===e.key);if(b){e.preventDefault();b.click();return}}
  if(CUR&&/^[1-9]$/.test(e.key)&&vNomes()[+e.key-1]){e.preventDefault();irVisao(vNomes()[+e.key-1]);return}
  if(CUR){if(e.key==="?"){e.preventDefault();atalhos()}
    else if(e.key==="Backspace"){e.preventDefault();fechar()}
    else if(e.key==="j"||e.key==="k"){const ids=EST.cartoes.filter(busca).map(x=>x.id),i=ids.indexOf(CUR),n=ids[i+(e.key==="k"?1:-1)];if(n){e.preventDefault();abrir(n,{trocar:true})}}
    else if(e.key==="z"&&Q.desfazer){e.preventDefault();desfazer()}
    return}
  const cards=[...document.querySelectorAll("#board .card")],i=cards.indexOf(document.activeElement);
  if(e.key==="j"||e.key==="k"){e.preventDefault();const n=cards[Math.max(0,Math.min(cards.length-1,i<0?0:i+(e.key==="k"?1:-1)))];if(n){n.focus();n.scrollIntoView({block:"nearest"})}}
  else if(e.key==="z"&&Q.desfazer){e.preventDefault();desfazer()}
  else if(e.key==="n"&&Q.novo){e.preventDefault();novo()}
  else if(/^[1-9]$/.test(e.key)&&vNomes()[+e.key-1]){e.preventDefault();irVisao(vNomes()[+e.key-1])}
  else if(e.key==="?"){e.preventDefault();atalhos()}})
async function aplicaURL(){const r=rota();Object.keys(FIL).forEach(k=>delete FIL[k]);Object.assign(FIL,r.f);
  VISAO=r.visao&&Q.visoes[r.visao]?r.visao:(Q.inicio||vNomes()[0]);await load();
  if(r.id){await abrir(r.id,{nopush:true})}else if(CUR)fechar({nopush:true})}
window.addEventListener("popstate",aplicaURL);
(async()=>{try{Q=await api("/api/quadro")}catch(e){$("#board").textContent=e.message;return}
  $("#nome").textContent=Q.nome;$("#brand").onclick=e=>{e.preventDefault();irVisao(Q.inicio||vNomes()[0])};abasProjeto();
  await aplicaURL();
  setInterval(async()=>{if(document.hidden)return;try{const v=(await api("/api/versao")).versao;if(!ONLINE){ONLINE=true;aviso("rodape","Servidor de volta");indicadores()}if(v!==VERS)load(true)}catch(e){if(ONLINE){ONLINE=false;aviso("erro","Servidor offline");indicadores()}}},5000);
  window.addEventListener("focus",()=>load(true))})();
