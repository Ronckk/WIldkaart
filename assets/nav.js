// Menubalk (gedeeld door alle pagina's): menuknop op een telefoon, de actieve knop scrolt naar boven en de submenu's klappen uit.
(function(){
  // ---- telefoon: de menuknop klapt het menu open en dicht ----
  var header = document.querySelector('.site-header'), navToggle = document.getElementById('navToggle');
  function setMenu(on){
    if (!header || !navToggle) return;
    header.classList.toggle('nav-open', on);
    navToggle.setAttribute('aria-expanded', on ? 'true' : 'false');
    navToggle.setAttribute('aria-label', on ? 'Menu sluiten' : 'Menu');
  }
  if (navToggle){
    navToggle.addEventListener('click', function(e){ e.stopPropagation(); setMenu(!header.classList.contains('nav-open')); });
    document.addEventListener('keydown', function(e){
      if (e.key === 'Escape' && header.classList.contains('nav-open')){ setMenu(false); navToggle.focus(); }
    });
  }

  // ---- de actieve knop in het menu (de pagina waar je bent) scrolt naar boven ----
  var activeNav = document.querySelector('.nav-link.active');
  if (activeNav){
    activeNav.addEventListener('click', function(){
      window.scrollTo({ top:0, behavior:'smooth' });
    });
  }
  // ---- submenu's in de menubalk (Wolven > Voorspelling): pijltje of (op een computer) zweven klapt ze uit ----
  var openItem = null, closeTimer = null;
  function setOpen(item, on){
    var toggle = item.querySelector('.nav-sub-toggle'), sub = item.querySelector('.nav-sub');
    if (!toggle || !sub) return;
    if (on){
      var r = item.getBoundingClientRect();
      sub.hidden = false;
      sub.style.top = Math.round(r.bottom - 2) + 'px';
      sub.style.left = Math.max(8, Math.min(Math.round(r.left), window.innerWidth - sub.offsetWidth - 8)) + 'px';
    } else {
      sub.hidden = true;
    }
    item.classList.toggle('open', on);
    toggle.setAttribute('aria-expanded', on ? 'true' : 'false');
    openItem = on ? item : (openItem === item ? null : openItem);
  }
  function closeAll(){ if (openItem) setOpen(openItem, false); }
  var canHover = window.matchMedia && window.matchMedia('(hover:hover)').matches;
  Array.prototype.forEach.call(document.querySelectorAll('.nav-item.has-sub'), function(item){
    item.querySelector('.nav-sub-toggle').addEventListener('click', function(e){
      e.stopPropagation();
      var on = !item.classList.contains('open');
      closeAll();
      setOpen(item, on);
    });
    if (canHover){
      item.addEventListener('mouseenter', function(){ clearTimeout(closeTimer); if (!item.classList.contains('open')){ closeAll(); setOpen(item, true); } });
      item.addEventListener('mouseleave', function(){ closeTimer = setTimeout(function(){ setOpen(item, false); }, 180); });
      item.querySelector('.nav-sub').addEventListener('mouseenter', function(){ clearTimeout(closeTimer); });
      item.querySelector('.nav-sub').addEventListener('mouseleave', function(){ closeTimer = setTimeout(function(){ setOpen(item, false); }, 180); });
    }
  });
  document.addEventListener('click', closeAll);
  document.addEventListener('keydown', function(e){
    if (e.key === 'Escape' && openItem){ var t = openItem.querySelector('.nav-sub-toggle'); closeAll(); t.focus(); }
  });
  window.addEventListener('resize', closeAll);
  window.addEventListener('scroll', closeAll, { passive:true });
})();
