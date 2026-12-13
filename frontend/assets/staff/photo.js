document.addEventListener("DOMContentLoaded", () => {
  const field = document.querySelector("#id_photo");
  const preview = document.querySelector("#photo-preview");
  if (!field || !preview) return;
  const original = preview.getAttribute("src");
  const status = document.querySelector(".photo-status");
  let selected;
  field.addEventListener("change", () => {
    if (selected) URL.revokeObjectURL(selected);
    selected = field.files[0] && URL.createObjectURL(field.files[0]);
    const source = selected || original;
    if (source) preview.src = source;
    else preview.removeAttribute("src");
    preview.hidden = !source;
    status.textContent = field.files[0]?.name || "";
  });
});
