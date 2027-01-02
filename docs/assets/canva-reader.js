(() => {
  const page = new URLSearchParams(location.search).get('page');
  if (!page || !/^[A-Za-z0-9_-]+$/.test(page)) return;

  const reader = document.getElementById('reader');
  const url = new URL(reader.src);
  url.hash = 'page-' + page;
  reader.src = url.href;
})();
