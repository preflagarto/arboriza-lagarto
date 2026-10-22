document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-photo-input]').forEach(input => {
    input.addEventListener('change', () => {
      const preview = input.closest('[data-photo-drop]').querySelector('[data-photo-preview]');
      const file = input.files && input.files[0];
      if (!file) return;
      if (!file.type.startsWith('image/')) {
        alert('Selecione um arquivo de imagem válido.');
        input.value = '';
        return;
      }
      if (file.size > 12 * 1024 * 1024) {
        alert('Cada fotografia deve ter até 12 MB.');
        input.value = '';
        return;
      }
      if (preview.dataset.objectUrl) URL.revokeObjectURL(preview.dataset.objectUrl);
      const objectUrl = URL.createObjectURL(file);
      preview.dataset.objectUrl = objectUrl;
      preview.classList.add('has-photo');
      preview.innerHTML = '';
      const image = document.createElement('img');
      image.src = objectUrl;
      image.alt = 'Prévia de ' + file.name;
      preview.appendChild(image);
      const label = input.closest('[data-photo-drop]').querySelector('.photo-choose');
      if (label) label.textContent = 'Trocar imagem ↗';
    });
  });
  document.querySelectorAll('form[data-confirm]').forEach(form => {
    form.addEventListener('submit', event => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });
});
