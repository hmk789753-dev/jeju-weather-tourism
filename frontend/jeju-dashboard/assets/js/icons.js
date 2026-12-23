/* 아이콘 스프라이트 — <svg class="ic"><use href="#i-이름"/></svg> 로 사용 */
(function(){
  var S = [
    '<symbol id="i-grid" viewBox="0 0 24 24"><rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/><rect x="3.5" y="13.5" width="7" height="7" rx="2"/><rect x="13.5" y="13.5" width="7" height="7" rx="2"/></symbol>',
    '<symbol id="i-chart" viewBox="0 0 24 24"><path d="M4 20h16"/><path d="M7 16v-4M12 16V7M17 16v-6"/></symbol>',
    '<symbol id="i-map" viewBox="0 0 24 24"><path d="M9 4 3.5 6v14L9 18l6 2 5.5-2V4L15 6 9 4z"/><path d="M9 4v14M15 6v14"/></symbol>',
    '<symbol id="i-flag" viewBox="0 0 24 24"><path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/></symbol>',
    '<symbol id="i-therm" viewBox="0 0 24 24"><path d="M10 14.5V5a2 2 0 1 1 4 0v9.5a4 4 0 1 1-4 0z"/><path d="M12 11v6"/></symbol>',
    '<symbol id="i-info" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5M12 7.8v.1"/></symbol>',
    '<symbol id="i-arrow" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></symbol>',
    '<symbol id="i-pin" viewBox="0 0 24 24"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></symbol>',
    '<symbol id="i-spring" viewBox="0 0 24 24"><path d="M12 21v-8.6"/><path d="M12 13.4c-3.7 0-6.3-1.8-6.6-5.2 3.7-.2 6.3 1.6 6.6 5.2z"/><path d="M12 12.6c.2-4.1 2.9-6.5 7.1-6.6-.1 4.2-2.9 6.5-7.1 6.6z"/><path d="M8.3 21h7.4"/></symbol>',
    '<symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.1"/><path d="M12.00 5.40L12.00 2.00M16.67 7.33L18.29 5.71M18.60 12.00L22.00 12.00M16.67 16.67L18.29 18.29M12.00 18.60L12.00 22.00M7.33 16.67L5.71 18.29M5.40 12.00L2.00 12.00M7.33 7.33L5.71 5.71"/></symbol>',
    '<symbol id="i-leaf" viewBox="0 0 24 24"><path d="M4.5 19.5C4.5 10.5 10 5 20 4.5c-.4 9.8-6 15-15.5 15z"/><path d="M7 17.2c2.6-3.6 5.6-6.1 9.4-8"/></symbol>',
    '<symbol id="i-snow" viewBox="0 0 24 24" stroke-width="1.3"><path d="M12 12V2.2M12 5.4 10.1 3.6M12 5.4l1.9-1.8M12 8.6 9.6 6.4M12 8.6l2.4-2.2"/><g transform="rotate(60 12 12)"><path d="M12 12V2.2M12 5.4 10.1 3.6M12 5.4l1.9-1.8M12 8.6 9.6 6.4M12 8.6l2.4-2.2"/></g><g transform="rotate(120 12 12)"><path d="M12 12V2.2M12 5.4 10.1 3.6M12 5.4l1.9-1.8M12 8.6 9.6 6.4M12 8.6l2.4-2.2"/></g><g transform="rotate(180 12 12)"><path d="M12 12V2.2M12 5.4 10.1 3.6M12 5.4l1.9-1.8M12 8.6 9.6 6.4M12 8.6l2.4-2.2"/></g><g transform="rotate(240 12 12)"><path d="M12 12V2.2M12 5.4 10.1 3.6M12 5.4l1.9-1.8M12 8.6 9.6 6.4M12 8.6l2.4-2.2"/></g><g transform="rotate(300 12 12)"><path d="M12 12V2.2M12 5.4 10.1 3.6M12 5.4l1.9-1.8M12 8.6 9.6 6.4M12 8.6l2.4-2.2"/></g></symbol>',
    '<symbol id="i-cloud" viewBox="0 0 24 24"><path d="M7 18.5h10a4 4 0 0 0 .6-7.96A5.5 5.5 0 0 0 7.1 9.6 4.5 4.5 0 0 0 7 18.5z"/></symbol>',
    '<symbol id="i-cloud2" viewBox="0 0 24 24"><path d="M9 4.5V3M4.2 6.7l-1-1M14 6.7l1-1M3 11.5H1.5"/><path d="M5.6 12.2A3.8 3.8 0 0 1 12.4 9"/><path d="M9 20h8.5a3.5 3.5 0 0 0 .5-6.96A4.8 4.8 0 0 0 9 13a3.5 3.5 0 0 0 0 7z"/></symbol>',
    '<symbol id="i-rain" viewBox="0 0 24 24"><path d="M7 15h10a3.8 3.8 0 0 0 .5-7.56A5.2 5.2 0 0 0 7.2 6.6 4.2 4.2 0 0 0 7 15z"/><path d="M8.5 18l-1 2.5M12.5 18l-1 2.5M16.5 18l-1 2.5"/></symbol>',
    '<symbol id="i-globe" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.5 3.5 5.3 3.5 8.5S14.5 18 12 20.5C9.5 18 8.5 15.2 8.5 12S9.5 6 12 3.5z"/></symbol>',
    '<symbol id="i-wave" viewBox="0 0 24 24"><path d="M2.5 9c2.4 0 2.4-2 4.8-2s2.4 2 4.7 2 2.4-2 4.7-2 2.4 2 4.8 2"/><path d="M2.5 15c2.4 0 2.4-2 4.8-2s2.4 2 4.7 2 2.4-2 4.7-2 2.4 2 4.8 2"/></symbol>',
    '<symbol id="i-mount" viewBox="0 0 24 24"><path d="M2.5 19.5 9 8l4 6.5 2.5-3.5 6 8.5z"/><path d="m7 11.5 2 1.5 2-1.5"/></symbol>',
    // 기관 브리핑 (2026-12-23): 클립보드 + 체크
    '<symbol id="i-brief" viewBox="0 0 24 24"><rect x="5" y="4.5" width="14" height="16.5" rx="2.5"/><path d="M9 4.5V3.5h6v1M8.8 12.5l2.2 2.2 4.2-4.4"/></symbol>',
    '<symbol id="i-cal" viewBox="0 0 24 24"><rect x="3.5" y="5" width="17" height="15.5" rx="3"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol>',
    '<symbol id="i-users" viewBox="0 0 24 24"><circle cx="9" cy="8.5" r="3.3"/><path d="M3 19.5c.6-3.4 3-5.3 6-5.3s5.4 1.9 6 5.3"/><path d="M15.5 5.6a3 3 0 0 1 0 5.8M17.5 14.6c1.9.6 3.1 2.3 3.5 4.9"/></symbol>',
    '<symbol id="i-wallet" viewBox="0 0 24 24"><path d="M4 7.5A2.5 2.5 0 0 1 6.5 5H18v3"/><rect x="4" y="8" width="16.5" height="11.5" rx="2.5"/><path d="M16 13.8h1.5"/></symbol>',
    '<symbol id="i-up" viewBox="0 0 24 24"><path d="M6 15l6-6 6 6"/></symbol>',
    '<symbol id="i-chev" viewBox="0 0 24 24"><path d="M7 10l5 5 5-5"/></symbol>',
    '<symbol id="i-search" viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></symbol>'
  ].join('');
  var d=document.createElement('div');
  JejuDom.set(d, '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'+S+'</defs></svg>');
  document.body.insertBefore(d.firstChild, document.body.firstChild);
})();
