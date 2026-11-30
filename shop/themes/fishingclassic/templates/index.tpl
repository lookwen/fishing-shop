{extends file='parent:index.tpl'}

{block name='page_content_top'}
  <h1 class="sr-only">Flyhouse – wędkarstwo muchowe</h1>
  <div class="fishing-home">
    {hook h='displayFishingHome'}
  </div>
{/block}

{block name='hook_home'}
  <div id="popularne-produkty">
    {hook h='displayHome' mod='ps_featuredproducts'}
  </div>
  {hook h='displayHome' mod='ps_specials'}
{/block}
