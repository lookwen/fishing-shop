(() => {
  const mobile = matchMedia('(max-width: 767px)');

  function init() {
    const search = document.querySelector('#search_widget');
    const desktopSearch = document.querySelector('[data-fishing-search-desktop]');
    const mobileSearch = document.querySelector('[data-fishing-search-mobile]');
    const menu = document.querySelector('#menu-icon');
    const menuPanel = document.querySelector('#mobile_top_menu_wrapper');
    for (const icon of document.querySelectorAll('#header .top-menu .material-icons, #header .user-info .material-icons')) {
      icon.setAttribute('aria-hidden', 'true');
    }
    if (menu && menuPanel) {
      const syncExpanded = () => menu.setAttribute(
        'aria-expanded', String(getComputedStyle(menuPanel).display !== 'none'),
      );
      new MutationObserver(syncExpanded).observe(menuPanel, {
        attributes: true, attributeFilter: ['style', 'class'],
      });
      const moveSearch = () => {
        if (search && desktopSearch && mobileSearch) {
          (mobile.matches ? mobileSearch : desktopSearch).append(search);
        }
        syncExpanded();
      };
      mobile.addEventListener('change', moveSearch);
      moveSearch();
    }

    for (const carousel of document.querySelectorAll('[data-fishing-carousel]')) {
      const slides = [...carousel.querySelectorAll('[data-fishing-slide]')];
      const controls = [...carousel.querySelectorAll('[data-fishing-select]')];
      const activate = (index) => {
        slides.forEach((slide) => { slide.hidden = slide.dataset.fishingSlide !== index; });
        controls.forEach((button) => button.setAttribute(
          'aria-pressed', String(button.dataset.fishingSelect === index),
        ));
      };
      controls.forEach((button) => button.addEventListener(
        'click', () => activate(button.dataset.fishingSelect),
      ));
      if (mobile.matches && slides.length >= 4) activate('4');
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
