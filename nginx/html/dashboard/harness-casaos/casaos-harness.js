(function(){
  const modal = document.getElementById('casaNavModal');
  const openButton = document.getElementById('openCasaMenu');
  const closeButton = document.getElementById('closeCasaMenu');
  const openModal = () => {
    if (!modal) return;
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    closeButton?.focus();
  };
  const closeModal = () => {
    if (!modal) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
    openButton?.focus();
  };

  openButton?.addEventListener('click', openModal);
  closeButton?.addEventListener('click', closeModal);
  modal?.addEventListener('click', (event) => {
    if (event.target && event.target.matches('[data-close-casa-menu]')) closeModal();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && modal?.classList.contains('open')) closeModal();
  });
})();
