// Keep the caption and source visible if an otherwise listed file cannot be decoded.
document.querySelectorAll('.research-figure img').forEach(image => {
  const unavailable = () => {
    image.hidden = true;
    image.nextElementSibling.hidden = false;
    image.closest('figure').querySelector('.research-observation').hidden = true;
  };
  image.addEventListener('error', unavailable);
  if (image.complete && !image.naturalWidth) unavailable();
});
