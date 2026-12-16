// Chapter seeking, the current chapter, and playback speed. No dependencies.
(function () {
  const v = document.getElementById('v');
  if (!v) return;
  const chapters = Array.from(document.querySelectorAll('.chapters button'));
  chapters.forEach(b => b.addEventListener('click', () => { v.currentTime = parseFloat(b.dataset.t) + 0.01; v.play(); }));
  v.addEventListener('timeupdate', () => {
    let cur = null;
    chapters.forEach(b => { if (parseFloat(b.dataset.t) <= v.currentTime + 0.05) cur = b; });
    chapters.forEach(b => b.classList.toggle('on', b === cur));
  });
  const speeds = Array.from(document.querySelectorAll('.speed button'));
  const setRate = r => { v.playbackRate = r; speeds.forEach(b => b.classList.toggle('on', parseFloat(b.dataset.rate) === r)); localStorage.setItem('svh-rate', r); };
  speeds.forEach(b => b.addEventListener('click', () => setRate(parseFloat(b.dataset.rate))));
  setRate(parseFloat(localStorage.getItem('svh-rate') || '1'));
  // HLS if the page was packaged with --hls and the browser plays it natively (Safari, iOS)
  const src = v.dataset.src;
  if (src && src.endsWith('.m3u8') && v.canPlayType('application/vnd.apple.mpegurl')) v.src = src;
})();
