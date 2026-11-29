<div id="search_widget" class="search-widgets" data-search-controller-url="{$search_controller_url}">
  <form method="get" action="{$search_controller_url}" role="search">
    <input type="hidden" name="controller" value="search">
    <input type="text" name="s" value="{$search_string}" placeholder="Szukaj w naszym katalogu" aria-label="Szukaj w sklepie">
    <button type="submit" aria-label="Szukaj">
      <i class="material-icons" aria-hidden="true">search</i>
    </button>
  </form>
</div>
