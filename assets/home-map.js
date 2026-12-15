// Homepage (index.html): de kaart van Nederland met alle diersoorten, de cijfers erboven en het zoeken.
// Alle berekeningen (tellingen, filters, clusters) komen uit assets/site.js, map-base.js en map-tools.js; hier staat alleen wat de
// homepage zelf doet. De tabel "Net binnen gekomen", de grafiek en de verwachting staan in assets/home-stats.js.
(function(){
  if (!window.WDK || !window.L) return;
  var WDK = window.WDK;
  var TYPE_LABEL = WDK.TYPE_LABEL, fmtDate = WDK.fmtDate, nameHtml = WDK.nameHtml, stripExact = WDK.stripExact;

  var SPECIES = WDK.loadAll().map(function(d){
    var sp = d.species;
    return { key:sp.key, label:sp.label, emoji:sp.emoji, color:sp.color, page:sp.page, mapName:sp.mapName, rows:d.all };
  });
  var mapEl = document.getElementById('map');
  if (!mapEl || !SPECIES.length) return;

  // kleur per soort melding (de vorm volgt uit hetzelfde type, zie WDK.placeMarkers)
  var COLORS = { zichtmelding:'var(--s-zicht)', aanval:'var(--s-aanval)', jonkies:'var(--s-jonkies)', overig:'var(--s-overig)' };
  var INITIAL_CENTER = [52.18, 5.30], INITIAL_ZOOM = 7; // heel Nederland in beeld
  var map = WDK.baseMap('map', { center:INITIAL_CENTER, zoom:INITIAL_ZOOM });
  var CL = WDK.clusterLayer(map);
  var mapWrap = document.querySelector('.map-wrap');

  function popupHtml(species, b){
    var html = '<div class="tt-name">' + species.emoji + ' ' + nameHtml(b.n) + '</div>';
    Object.keys(b.c).forEach(function(k){
      if (b.c[k]) html += '<div class="tt-row"><span>' + (TYPE_LABEL[k] || k) + '</span><span>' + b.c[k] + '</span></div>';
    });
    var recent = b.ev.slice(0, 5);
    if (recent.length){
      html += '<div class="tt-dates">' + recent.map(function(e){
        return '<div class="date-row">' + fmtDate(e.d) + (e.tm ? ', ' + e.tm : '') + ' &middot; ' + (e.diersoort ? WDK.esc(e.diersoort) + ' &middot; ' : '') +
          (TYPE_LABEL[e.ty] || e.ty) + (WDK.victimsLabel ? WDK.victimsLabel(e) : '') + '</div>';
      }).join('') + (b.ev.length > 5 ? '<div>+ ' + (b.ev.length - 5) + ' eerdere</div>' : '') + '</div>';
    }
    html += '<div class="tt-dates"><a href="' + species.page + '">Bekijk op de ' + species.mapName + '</a></div>';
    return html;
  }

  // ---- cijfers boven de kaart: volgen de filters ----
  var statsEl = document.getElementById('stats');
  function renderStats(rows){
    var s = WDK.stats(rows), label = WDK.periodLabel(s);
    statsEl.innerHTML =
      '<div class="stat"><div class="n">' + s.total + '</div><div class="l">Meldingen</div></div>' +
      '<div class="stat k-zicht"><div class="n">' + s.byType.zichtmelding + '</div><div class="l">Zichtmeldingen</div></div>' +
      '<div class="stat k-aanval"><div class="n">' + s.byType.aanval + '</div><div class="l">Aanvallen op vee</div></div>' +
      '<div class="stat"><div class="n">' + s.places + '</div><div class="l">Plaatsen' + (label ? ' &middot; ' + label : '') + '</div></div>';
  }

  // ---- de stippen voor het huidige filter ----
  function render(){
    var f = EX.get();
    var visible = f.soort || SPECIES.map(function(s){ return s.key; });
    var items = [], shown = [], latest = null, total = 0, places = 0;
    SPECIES.forEach(function(species){
      if (visible.indexOf(species.key) < 0) return;
      var rows = WDK.applyFilter(species.rows, species.key, f);
      var pm = WDK.placeMarkers(rows, {
        color:function(b){ return COLORS[b.dom] || COLORS.overig; },
        popup:function(b){ return popupHtml(species, b); },
        label:function(b){ return species.label + ', ' + stripExact(b.n).base + ', ' + b.t + (b.t === 1 ? ' melding' : ' meldingen'); },
        radius:[8, 18],
        id:function(b){ return species.key + '::' + b.id; }
      });
      items = items.concat(pm.items);
      shown = shown.concat(rows);
      places += rows.length;
      rows.forEach(function(b){ total += b.t; });
      if (pm.latest && (!latest || pm.latest.ev[0].d > latest.b.ev[0].d)) latest = { b:pm.latest, id:pm.latestId };
    });
    CL.setItems(items, { halo: latest && latest.id });
    CL.setVisible(f.dots !== false);
    renderStats(shown);
    EX.setSummary(total, places);
  }

  var allRows = SPECIES.reduce(function(all, s){ return all.concat(s.rows); }, []);
  var EX = WDK.mountExplorer({ el:document.getElementById('explorer'), map:map, rows:allRows, heat:false, dots:false, onChange:render,
    species:SPECIES.map(function(s){ return { key:s.key, label:s.label, emoji:s.emoji, color:s.color }; }) });

  // ---- plaats zoeken: de drukste plek eerst, over alle soorten heen ----
  var normalize = WDK.normalizeText;
  function findPlaces(q){
    var n = normalize(q), starts = [], contains = [];
    SPECIES.forEach(function(species){
      species.rows.forEach(function(b){
        var name = normalize(b.n), hit = { species:species, b:b };
        if (name.indexOf(n) === 0) starts.push(hit); else if (name.indexOf(n) !== -1) contains.push(hit);
      });
    });
    var seen = {};
    return starts.concat(contains).filter(function(h){
      var k = h.species.key + '|' + h.b.n; if (seen[k]) return false; seen[k] = true; return true;
    }).slice(0, 8).map(function(h){
      var b = h.b;
      return { key:h.species.key + '::' + b.id, label:stripExact(b.n).base, name:nameHtml(b.n),
        meta:h.species.emoji + ' ' + h.species.label + ' · laatste melding ' + fmtDate(b.ev[0].d) };
    });
  }
  function selectPlace(item){
    if (!CL.has(item.key)) EX.set({ soort:null, types:null, van:null, tot:null }); // door een filter verborgen? dan het filter wissen
    if (CL.has(item.key)) CL.openItem(item.key, Math.max(map.getZoom(), 13));      // zoomt zo nodig verder in, zodat de stip los staat
    WDK.revealMap(mapWrap);
  }
  WDK.mountSearch({ input:document.getElementById('placeSearch'), results:document.getElementById('searchResults'), find:findPlaces, onSelect:selectPlace });

  render();
})();
