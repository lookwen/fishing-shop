{extends file='parent:_partials/header.tpl'}

{block name='header_nav'}
  <a class="fishing-skip" href="#wrapper">Przejdź do treści</a>
  <div class="header-nav fishing-header">
    <div class="fishing-header-inner">
      <div id="_desktop_logo" class="hidden-sm-down">
        <a href="{$urls.pages.index}" aria-label="Flyhouse – strona główna">
          <img class="fishing-logo" src="{$urls.child_img_url}desktop-logo.webp" alt="" width="207" height="75">
        </a>
      </div>
      <div class="fishing-search hidden-sm-down" data-fishing-search-desktop>
        {hook h='displayTop' mod='ps_searchbar'}
      </div>
      <div class="fishing-account hidden-sm-down">
        {hook h='displayNav2' mod='ps_customersignin'}
        {hook h='displayNav2' mod='ps_shoppingcart'}
      </div>
      <div class="fishing-mobile hidden-md-up">
        <a class="fishing-mobile-logo" href="{$urls.pages.index}" aria-label="Flyhouse – strona główna">
          <img src="{$urls.child_img_url}mobile-logo.webp" alt="" width="140" height="96">
        </a>
        <div id="_mobile_user_info"></div>
        <div id="_mobile_cart"></div>
        <button id="menu-icon" type="button" aria-label="Menu" aria-expanded="false" aria-controls="mobile_top_menu_wrapper">
          <i class="material-icons" aria-hidden="true">menu</i>
        </button>
      </div>
    </div>
  </div>
{/block}

{block name='header_top'}
  <nav class="fishing-utility hidden-sm-down" aria-label="Informacje">
    <a href="{$urls.pages.index}">Strona główna</a>
    {assign var='fishingAbout' value=Configuration::get('FISHING_CMS_ABOUT')}
    {assign var='fishingDelivery' value=Configuration::get('FISHING_CMS_DELIVERY')}
    <a href="{url entity='cms' id=$fishingAbout}">O sklepie</a>
    <a href="{url entity='cms' id=$fishingDelivery}">Dostawa</a>
    <a href="{$urls.pages.contact}">Kontakt</a>
  </nav>
  {if $page.page_name !== 'index'}
    <div class="fishing-catalog-nav">
      {hook h='displayTop' mod='ps_mainmenu'}
    </div>
  {/if}
  <div id="mobile_top_menu_wrapper" class="hidden-md-up" style="display:none">
    <div data-fishing-search-mobile></div>
    <div class="js-top-menu mobile" id="_mobile_top_menu"></div>
  </div>
  {hook h='displayNavFullWidth'}
{/block}
