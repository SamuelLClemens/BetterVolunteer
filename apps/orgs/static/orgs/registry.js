// Registration form: the register-number box follows the chosen country and kind (the page works without this script).
(() => {
  const form = document.querySelector("form[data-registry]");
  if (!form) return;
  const hints = JSON.parse(form.dataset.registry);
  const { country, kind, identifier } = form.elements;
  const box = identifier && identifier.closest(".field");
  if (!country || !kind || !box) return;
  const label = box.querySelector("label");
  const help = box.querySelector(".help");
  const sync = () => {
    const hint = hints[country.value];
    box.hidden = !hint || kind.value !== "nonprofit";
    if (hint) {
      label.textContent = hint.label;
      if (help) help.textContent = hint.help;
    }
  };
  country.addEventListener("change", sync);
  kind.addEventListener("change", sync);
  sync();
})();
