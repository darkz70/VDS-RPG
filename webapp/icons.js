/* Собственный набор значков: маркер [[имя]] в тексте заменяется на SVG */
(function () {
  var G = {moon:"M15 2a10 10 0 1 0 7 15A8 8 0 0 1 15 2z",blood:"M12 2l6 10a6.5 6.5 0 1 1-12 0z",fire:"M13 2l1 6 4-2c3 7 1 16-6 16S3 15 7 8l2 4z",ice:"M12 2l3 5h5l-3 5 3 5h-5l-3 5-3-5H4l3-5-3-5h5z",void:"M12 2a10 10 0 1 0 .1 0zM12 7a5 5 0 1 1-.1 0z",chaos:"M12 2c7 0 10 6 8 11l-4-4-3 6-6-2 2 8C0 19 1 2 12 2z",skull:"M12 2c6 0 9 4 9 9l-4 4v6h-3v-3h-4v3H7v-6l-4-4c0-5 3-9 9-9zM7 9l1 4 3-2zM17 9l-4 2 3 2z",spark:"M12 1l3 8 8 3-8 3-3 8-3-8-8-3 8-3z",bolt:"M14 1L4 14h6l-1 9 11-14h-7z",leaf:"M21 3C9 3 3 9 5 17l-2 4 3 1 2-3c9 2 14-6 13-16z",crystal:"M7 2h10l5 7-10 13L2 9z",gear:"M10 2h4l1 4 4 1 3 4-3 3 1 5-5 1-3 3-3-3-5-1 1-5-3-3 3-4 4-1zM12 8a4 4 0 1 0 .1 0z",crown:"M2 6l5 5 5-8 5 8 5-5-2 14H4z",dragon:"M3 3l7 4 4-4 1 5 6 5-3 3-5-1-2 3 4 4-9-1-3-7 3-4z",scorpion:"M14 2c6 1 8 8 4 12l-3 1 3 4-3 3-3-4-3 4-3-3 3-4-4-2 2-4 5 2c5 0 5-4 1-5z",wolf:"M3 2l6 5h6l6-5-1 11-8 9-8-9zM8 11l2 3 1-2zM16 11l-3 1 1 2z",eagle:"M2 6l8 3 2-4 2 4 8-3-5 9h-3l-2 6-2-6H7z",target:"M12 2a10 10 0 1 0 .1 0zM12 6a6 6 0 1 1-.1 0zM12 10a2 2 0 1 0 .1 0z",dice:"M3 3h18v18H3zM7 7v3h3V7zM14 14v3h3v-3z",card:"M6 2h12v20H6zM12 7l-3 5 3 5 3-5z",trophy:"M6 2h12v2h4c0 5-2 7-5 8l-3 3v4h4v3H6v-3h4v-4l-3-3C4 11 2 9 2 4h4z",sword:"M21 2v5L10 18l2 2-2 2-3-3-3 3-2-2 3-3-3-3 2-2 2 2L17 2z",shield:"M12 2l9 3c0 9-3 14-9 17-6-3-9-8-9-17z",hero:"M12 2l5 6-2 4 6 10H3l6-10-2-4z",mask:"M3 4l9 2 9-2c1 10-2 16-9 18C5 20 2 14 3 4zM6 10l5 1-2 3zM18 10l-5 1 2 3z",bag:"M8 7V3h8v4h3l2 14H3L5 7zM10 5v2h4V5z",tools:"M14 2a6 6 0 0 0-1 9L3 19l3 3 9-10a6 6 0 0 0 7-8l-4 4-3-3z",user:"M12 2l5 5-5 5-5-5zM3 22c1-12 17-12 18 0z",users:"M8 4l4 4-4 4-4-4zM17 6l3 3-3 3-3-3zM1 21c0-10 14-10 14 0zM16 21c0-4-1-6-2-7 5-2 9 1 9 7z",news:"M4 3h16v18H4zM7 7v3h10V7zM7 13v2h10v-2zM7 17v1h7v-1z",play:"M5 3l16 9-16 9z",map:"M2 5l6-3 8 3 6-3v17l-6 3-8-3-6 3z",rift:"M15 1L8 10l3 2-5 11 12-13-4-2z",heart:"M12 21L2 11V6l4-3 6 4 6-4 4 3v5z",scroll:"M5 3h15v4h-3v14H4v-4h3V5z",potion:"M9 2h6v2l-1 1v5l6 9-2 3H6l-2-3 6-9V5L9 4z",flask:"M9 2h6v7l6 13H3L9 9z",orb:"M12 2a8 8 0 1 0 .1 0zM6 20h12v2H6z",wind:"M2 7h13V3l6 6H2zM2 12h18v3H2zM5 18h10l-4 4v-4z",wait:"M5 2h14v3l-5 7 5 7v3H5v-3l5-7-5-7z",refresh:"M12 3a9 9 0 1 0 9 9h-4a5 5 0 1 1-5-5v4l7-6-7-6z",alert:"M12 2l11 20H1zM11 9v6h2V9zM11 17v2h2v-2z",ok:"M2 13l4-4 4 4 9-10 3 4-12 14z",no:"M5 2l7 7 7-7 3 3-7 7 7 7-3 3-7-7-7 7-3-3 7-7-7-7z",lock:"M7 10V7a5 5 0 0 1 10 0v3h3v12H4V10zM9 10h6V7a3 3 0 0 0-6 0z",flag:"M4 2h2v2h15l-4 5 4 5H6v8H4z",bot:"M11 2h2v4h7v15H4V6h7zM7 11v3h3v-3zM14 11v3h3v-3z",up:"M12 2l9 10h-5v10H8V12H3z",box:"M12 2l10 5v10l-10 5-10-5V7zM4 8l8 4 8-4-8-4z",ticket:"M2 5h20v5a2 2 0 0 0 0 4v5H2v-5a2 2 0 0 0 0-4z",gift:"M3 8h5C3 4 10 0 12 6c2-6 9-2 4 2h5v5H3zM4 14h7v8H4zM13 14h7v8h-7z",plus:"M10 3h4v7h7v4h-7v7h-4v-7H3v-4h7z",horn:"M2 9h5l13-6v18L7 15H2z",search:"M10 2a8 8 0 1 0 5 14l5 6 3-3-6-5A8 8 0 0 0 10 2zm0 3a5 5 0 1 1-.1 0z"};
  var re = /\[\[([a-z]+)\]\]/g;
  function swap(node) {
    var s = node.nodeValue, p = node.parentNode;
    if (!p || s.indexOf("[[") < 0 || /^(SCRIPT|STYLE|TEXTAREA)$/.test(p.nodeName)) return;
    if (p.nodeName === "OPTION") { node.nodeValue = s.replace(re, ""); return; }
    var box = document.createElement("span");
    box.innerHTML = s.replace(/[&<>]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]; })
      .replace(re, function (m, n) { return G[n] ? '<svg class="gl gl-' + n + '" viewBox="0 0 24 24" aria-hidden="true"><path d="' + G[n] + '"/></svg>' : m; });
    if (!box.firstElementChild) return;
    while (box.firstChild) p.insertBefore(box.firstChild, node);
    p.removeChild(node);
  }
  function walk(n) {
    if (n.nodeType === 3) return swap(n);
    var w = document.createTreeWalker(n, NodeFilter.SHOW_TEXT), a = [], t;
    while ((t = w.nextNode())) a.push(t);
    a.forEach(swap);
  }
  new MutationObserver(function (list) {
    list.forEach(function (m) {
      if (m.type === "characterData") swap(m.target);
      else Array.prototype.forEach.call(m.addedNodes, walk);
    });
  }).observe(document.body, { childList: true, subtree: true, characterData: true });
  walk(document.body);
})();
