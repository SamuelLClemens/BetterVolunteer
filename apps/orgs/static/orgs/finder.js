// Find your nonprofit: the search box names the number of the chosen country, EIN or amuta number (the page works without this script).
(() => {
  const form = document.querySelector("form[data-finder]");
  const country = form && form.elements.country;
  const label = form && form.querySelector('label[for="find-q"]');
  if (!country || !label || country.tagName !== "SELECT") return;
  const sync = () => {
    const text = country.selectedOptions[0].dataset.label; // already in the page's language
    if (text) label.textContent = text;
  };
  country.addEventListener("change", sync);
  sync();
})();
