(() => {
  const year=document.querySelector("[data-year]");
  if(year) year.textContent=String(new Date().getFullYear());
  const menu=document.querySelector(".menu-toggle");
  const nav=document.querySelector("#primary-nav");
  if(menu&&nav){
    menu.addEventListener("click",()=>{const open=menu.getAttribute("aria-expanded")==="true";menu.setAttribute("aria-expanded",String(!open));nav.classList.toggle("open",!open)});
    nav.querySelectorAll("a").forEach(link=>link.addEventListener("click",()=>{menu.setAttribute("aria-expanded","false");nav.classList.remove("open")}));
  }
  document.querySelectorAll("[data-copy-target]").forEach(button=>button.addEventListener("click",async()=>{
    const target=document.getElementById(button.dataset.copyTarget);
    const value=button.dataset.copyText||(target?target.innerText:"");
    if(!value)return;
    const old=button.textContent;
    try{await navigator.clipboard.writeText(value);button.textContent="COPIED"}catch{button.textContent="COPY MANUALLY"}
    setTimeout(()=>button.textContent=old,1500);
  }));
  const saved=localStorage.getItem("ashz-theme");
  if(saved==="light")document.body.dataset.theme="light";
  const theme=document.createElement("button");
  theme.className="theme-toggle";theme.type="button";theme.setAttribute("aria-label","Toggle colour theme");
  theme.textContent=document.body.dataset.theme==="light"?"◐":"☼";
  if(nav)nav.append(theme);
  const wipe=document.createElement("div");wipe.className="theme-wipe";document.body.append(wipe);
  theme.addEventListener("click",()=>{
    const light=document.body.dataset.theme!=="light",r=theme.getBoundingClientRect();
    wipe.style.setProperty("--x",(r.left+r.width/2)+"px");wipe.style.setProperty("--y",(r.top+r.height/2)+"px");wipe.classList.add("active");
    setTimeout(()=>{document.body.dataset.theme=light?"light":"dark";localStorage.setItem("ashz-theme",light?"light":"dark");theme.textContent=light?"◐":"☼";setTimeout(()=>wipe.classList.remove("active"),80)},260);
  });
  if(!window.matchMedia("(prefers-reduced-motion: reduce)").matches&&"IntersectionObserver"in window){
    const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{if(entry.isIntersecting){entry.target.classList.add("is-visible");observer.unobserve(entry.target)}}),{threshold:.08});
    document.querySelectorAll("main section,.doc-section,.feature-card,.community-options article,.contribute-list a").forEach(el=>{el.classList.add("reveal");observer.observe(el)});
  }
})();