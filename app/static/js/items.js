const modal = document.getElementById("item-modal");
const form = document.getElementById("item-form");

function openItem(item) {
  form.reset();
  form.id.value = item ? item.id : "";
  document.getElementById("item-modal-title").textContent =
    item ? "Ubah barang" : "Tambah barang";
  if (item) {
    form.name.value = item.name;
    form.code.value = item.code || "";
    form.category_id.value = item.category_id;
    form.stock_total.value = item.stock_total;
    form.condition.value = item.condition;
    form.description.value = item.description || "";
  }
  modal.showModal();
}

const addButton = document.getElementById("add-item");
if (addButton) addButton.addEventListener("click", () => openItem(null));

document.querySelectorAll("[data-edit-item]").forEach((button) => {
  button.addEventListener("click", () => openItem({
    id: button.dataset.editItem,
    name: button.dataset.name,
    code: button.dataset.code,
    category_id: button.dataset.categoryId,
    stock_total: button.dataset.stockTotal,
    condition: button.dataset.condition,
    description: button.dataset.description,
  }));
});

if (form) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const id = form.id.value;
    const body = {
      name: form.name.value.trim(),
      code: form.code.value.trim() || null,
      category_id: Number(form.category_id.value),
      stock_total: Number(form.stock_total.value),
      condition: form.condition.value,
      description: form.description.value.trim() || null,
    };
    try {
      await api(id ? `/api/items/${id}` : "/api/items", {
        method: id ? "PUT" : "POST",
        body: JSON.stringify(body),
      });
      window.location.reload();
    } catch (error) {
      window.alert(error.message);
    }
  });
}
