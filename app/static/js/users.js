const form = document.getElementById("user-form");
const modal = document.getElementById("user-modal");

function openUser(user) {
  form.reset();
  form.id.value = user ? user.id : "";
  document.getElementById("user-modal-title").textContent =
    user ? "Ubah pengguna" : "Tambah pengguna";
  if (user) {
    form.name.value = user.name;
    form.email.value = user.email;
    form.role.value = user.role;
    form.is_active.value = user.active;
  }
  modal.showModal();
}

document.getElementById("add-user").addEventListener("click", () => openUser(null));

document.querySelectorAll("[data-edit-user]").forEach((button) => {
  button.addEventListener("click", () => openUser({
    id: button.dataset.editUser,
    name: button.dataset.name,
    email: button.dataset.email,
    role: button.dataset.role,
    active: button.dataset.active === "1" ? "1" : "0",
  }));
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = form.id.value;
  const body = {
    name: form.name.value.trim(),
    email: form.email.value.trim(),
    role: form.role.value,
    is_active: form.is_active.value === "1",
    password: form.password.value || null,
  };
  try {
    await api(id ? `/api/users/${id}` : "/api/users", {
      method: id ? "PUT" : "POST",
      body: JSON.stringify(body),
    });
    window.location.reload();
  } catch (error) {
    window.alert(error.message);
  }
});
