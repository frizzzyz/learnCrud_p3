const modal = document.getElementById("category-modal");
const form = document.getElementById("category-form");

function openCategory(item) {
  form.reset();
  form.id.value = item ? item.id : "";
  document.getElementById("category-modal-title").textContent =
    item ? "Ubah kategori" : "Tambah kategori";
  if (item) {
    form.name.value = item.name;
    form.description.value = item.description || "";
  }
  modal.showModal();
}

document.getElementById("add-category")
  .addEventListener("click", () => openCategory(null));

document.querySelectorAll("[data-edit-category]").forEach((button) => {
  button.addEventListener("click", () => openCategory({
    id: button.dataset.editCategory,
    name: button.dataset.name,
    description: button.dataset.description,
  }));
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = form.id.value;
  const body = {
    name: form.name.value.trim(),
    description: form.description.value.trim() || null,
  };
  try {
    await api(id ? `/api/categories/${id}` : "/api/categories", {
      method: id ? "PUT" : "POST",
      body: JSON.stringify(body),
    });
    window.location.reload();
  } catch (error) {
    window.alert(error.message);
  }
});
