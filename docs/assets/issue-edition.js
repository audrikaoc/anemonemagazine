(() => {
  const reader = document.getElementById('reader');
  const viewport = reader.querySelector('.edition-pages');
  const controls = reader.querySelector('.edition-controls');
  const pages = [...viewport.querySelectorAll('#contents, .issue-story, .issue-art-grid figure')];
  const collections = viewport.querySelectorAll('.issue-art-collection');

  function setLink(selector, page) {
    const link = controls.querySelector(selector);
    if (page) link.href = '#' + page.id;
    else link.removeAttribute('href');
  }

  function showPage() {
    const target = document.getElementById(location.hash.slice(1));
    // Preserve old links to an artist, section or individual work.
    const selected = pages.find(page => page.contains(target) || target?.contains(page)) || pages[0];
    const index = pages.indexOf(selected);
    for (const page of pages) page.hidden = page !== selected;
    for (const group of collections) group.hidden = !group.contains(selected);
    setLink('[data-previous]', pages[index - 1]);
    setLink('[data-next]', pages[index + 1]);
    controls.querySelector('[role="status"]').textContent = (index + 1) + ' / ' + pages.length;
    viewport.scrollTop = 0;
    if (target && reader.contains(target)) {
      reader.scrollIntoView({block: 'center'});
      viewport.focus({preventScroll: true});
    }
  }

  reader.classList.add('paged');
  controls.hidden = false;
  showPage();
  window.addEventListener('hashchange', showPage);
})();
