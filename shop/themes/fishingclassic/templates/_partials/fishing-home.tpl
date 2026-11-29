<div class="fishing-hero-grid">
  <nav class="fishing-categories" aria-labelledby="fishing-categories-title">
    <h2 id="fishing-categories-title">Kategorie</h2>
    {hook h='displayTop' mod='ps_mainmenu'}
  </nav>
  <section class="fishing-carousel" aria-label="Polecane oferty" data-fishing-carousel>
    {foreach $fishing_slides as $slide}
      <a class="fishing-slide" href="{$slide.url|escape:'html':'UTF-8'}" data-fishing-slide="{$slide@iteration}" {if !$slide@first}hidden{/if}>
        <img src="{$urls.child_img_url}{$slide.image|escape:'html':'UTF-8'}.webp"
             alt="{$slide.title|escape:'html':'UTF-8'}" width="1100" height="490"
             {if $slide@first}fetchpriority="high"{else}loading="lazy"{/if}>
      </a>
    {/foreach}
    <div class="fishing-carousel-controls" aria-label="Wybór baneru">
      {foreach $fishing_slides as $slide}
        <button type="button" data-fishing-select="{$slide@iteration}" aria-label="{$slide.title|escape:'html':'UTF-8'}"
                aria-pressed="{if $slide@first}true{else}false{/if}"><span aria-hidden="true"></span></button>
      {/foreach}
    </div>
  </section>
</div>

<section class="fishing-promos" aria-label="Odkryj wędkarstwo muchowe">
  {foreach $fishing_promos as $tile}
    <a class="fishing-tile" href="{$tile.url|escape:'html':'UTF-8'}">
      <img src="{$urls.child_img_url}{$tile.image|escape:'html':'UTF-8'}.webp" alt="" width="445" height="280" loading="lazy">
      <span>{$tile.title|escape:'html':'UTF-8'}</span>
    </a>
  {/foreach}
</section>

<section class="fishing-departments" aria-labelledby="fishing-departments-title">
  <h2 id="fishing-departments-title">Polecane kategorie</h2>
  <div class="fishing-department-list">
    {foreach $fishing_departments as $tile}
      <a class="fishing-tile" href="{$tile.url|escape:'html':'UTF-8'}">
        <img src="{$urls.child_img_url}{$tile.image|escape:'html':'UTF-8'}.webp" alt="" width="320" height="240" loading="lazy">
        <span>{$tile.title|escape:'html':'UTF-8'}</span>
      </a>
    {/foreach}
  </div>
</section>
