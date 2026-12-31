(function(){
"use strict";
var prose=new Map(),timer=null;
  function clean(s) { return String(s == null ? "" : s).replace(/\s+/g, " ").trim(); }
  function str(s) { return typeof s === "string" ? s.trim() : ""; }
  function own(n) {
    var e = n && (n.nodeType === 1 ? n : n.parentElement);
    return !!(e && e.closest(".rd-prose,.rd-actions,#rd-toast"));
  }

  // Buat rentang paragraf tanpa memotong kalimat.
  function ranges(text, synopsis) {
    var out = [];
    var line = /[^\r\n]+/g, lm;
    while ((lm = line.exec(text))) {
      var start = lm.index, end = start + lm[0].length;
      while (start < end && /\s/.test(text[start])) start++;
      while (end > start && /\s/.test(text[end - 1])) end--;
      if (start >= end) continue;
      var t = text.slice(start, end);
      if (t.length <= (synopsis ? 220 : 320)) { out.push([start, end]); continue; }

      var sentences = [], last = 0, m;
      var boundary = /(?:[.!?…]+[”’"'\u00bb」』）)\]]*|[。！？]+[”’」』）)]*)/g;
      while ((m = boundary.exec(t))) {
        var after = m.index + m[0].length;
        var cjk = /^[。！？]/.test(m[0]);
        if (after < t.length && !/\s/.test(t[after]) && !cjk) continue;
        var before = t.slice(0, after);
        if (m[0] === "." && /(?:^|\s)(?:Mr|Mrs|Ms|Dr|Prof|St|No|vs|hlm|dll|dsb|dst|contoh|cth|[A-Z])\.$/.test(before)) continue;
        if (after > last) {
          sentences.push([last, after]);
          last = after;
        }
      }
      if (last < t.length && t.slice(last).trim()) sentences.push([last, t.length]);
      if (!sentences.length) { out.push([start, end]); continue; }

      var groupStart = -1, groupEnd = -1, count = 0;
      var local = [];
      function flush() {
        if (groupStart >= 0) local.push([groupStart, groupEnd]);
        groupStart = -1; count = 0;
      }
      sentences.forEach(function (s) {
        var a = start + s[0], b = start + s[1];
        while (a < b && /\s/.test(text[a])) a++;
        while (b > a && /\s/.test(text[b - 1])) b--;
        if (a >= b) return;
        if (groupStart < 0) groupStart = a;
        groupEnd = b; count++;
        var len = groupEnd - groupStart;
        if (count >= 3 || (count >= 2 && len >= 180) || len >= 260) flush();
      });
      flush();
      out.push.apply(out, local);
    }
    return out;
  }

  function flatten(el) {
    var text = "", parts = [];
    function walk(node, marks) {
      Array.prototype.forEach.call(node.childNodes, function (n) {
        if (n.nodeType === 3) {
          var v = n.nodeValue || "";
          parts.push({start:text.length,end:text.length+v.length,marks:marks});
          text += v;
        } else if (n.nodeType === 1) {
          if (n.tagName === "BR") text += "\n";
          else walk(n, /^(MARK|STRONG|B|EM|I|U|A|SPAN)$/.test(n.tagName) ? marks.concat([n]) : marks);
        }
      });
    }
    walk(el, []);
    return {text:text,parts:parts};
  }

  function format(el) {
    var syn = false;
    var st = prose.get(el);
    var sig = el.innerHTML;
    if (st && st.sig === sig && st.out.isConnected) {
      if (st.out.hidden !== el.hidden) st.out.hidden = el.hidden;
      return;
    }
    if (!syn && el.closest("a,button,label,summary,nav,footer,select,form,table,[role=button],[role=tab],pre")) return;
    if (el.querySelector("button,input,select,textarea,img,svg,p,div,ul,ol,table,pre")) {
      if (st) restore(el);
      return;
    }
    var f = flatten(el), text = f.text;
    if (!text.trim()) {
      if (st) restore(el);
      return;
    }
    if (!syn && text.trim().length < 100 && !/\n/.test(text.trim())) {
      if (st) restore(el);
      return;
    }
    var rr = ranges(text, syn);
    var out = st ? st.out : document.createElement("div");
    out.className = "rd-prose" + (syn ? " rd-syn" : " rd-general") + (el.matches(".gy-sub,.fb-sub,.ps-sub,.pk-sub,.ap-sub") ? " rd-sub" : "");
    out.textContent = "";
    rr.forEach(function (r) {
      var p = document.createElement("p");
      f.parts.forEach(function (part) {
        var a = Math.max(r[0], part.start), b = Math.min(r[1], part.end);
        if (a >= b) return;
        var node = document.createTextNode(text.slice(a,b));
        for (var i = part.marks.length - 1; i >= 0; i--) {
          var wrap = part.marks[i].cloneNode(false);
          wrap.removeAttribute("id");
          wrap.appendChild(node);
          node = wrap;
        }
        p.appendChild(node);
      });
      out.appendChild(p);
    });
    out.hidden = !!el.hidden;
    // Biarkan simpul asli tetap di tempatnya agar React dapat memperbaruinya.
    el.classList.add("rd-source");
    el.setAttribute("aria-hidden", "true");
    if (!st || out.parentNode !== el.parentNode || el.nextSibling !== out) el.insertAdjacentElement("afterend", out);
    prose.set(el,{sig:sig,out:out});
  }

  function restore(el) {
    var st = prose.get(el);
    if (st) st.out.remove();
    el.classList.remove("rd-source");
    el.removeAttribute("aria-hidden");
    prose.delete(el);
  }


function scan(){
 timer=null;
 prose.forEach(function(st,el){if(!el.isConnected){st.out.remove();prose.delete(el);}});
 document.querySelectorAll('#root p,#root blockquote,#root div').forEach(function(el){
  if(el.closest('.rd-prose'))return;
  if(el.tagName==='DIV'){
   if(el.querySelector('div,p,section,article,ul,ol,table,svg,canvas,button,input,select,a[href] span'))return;
   var t=clean(el.textContent);
   if(t.length<100||!/[.!?]/.test(t))return;
   var cs=getComputedStyle(el);
   if(cs.display.indexOf('flex')>=0||cs.display.indexOf('grid')>=0)return;
   if(el.querySelectorAll('a').length>1)return;
  }
  if(el.matches('[class$="-foot"],[class$="-foot"] *'))return;
  try{format(el);}catch(e){console.error(e);}
 });
 // Poin alasan pada analisis berupa daftar; pertahankan struktur daftarnya.
 document.querySelectorAll('#root ul[class*="reason"] > li').forEach(function(li){li.classList.add('rd-list');});
}
function schedule(){if(!timer)timer=setTimeout(scan,120);}
function start(){
 scan();
 new MutationObserver(function(ms){
  for(var i=0;i<ms.length;i++){
   var m=ms[i];
   if(own(m.target))continue;
   if(m.type==='childList'){
    var ns=Array.prototype.slice.call(m.addedNodes).concat(Array.prototype.slice.call(m.removedNodes));
    if(ns.length&&ns.every(own))continue;
   }
   schedule();return;
  }
 }).observe(document.body,{childList:true,subtree:true,characterData:true});
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
