const note = document.getElementById("action-note");

async function post(path, body) {
  try {
    await api(path, { method: "POST", body: JSON.stringify(body || {}) });
    window.location.reload();
  } catch (error) {
    setNote(note, error.message, true);
  }
}

const decision = document.getElementById("decision-form");
if (decision) {
  const loanId = decision.dataset.loan;
  decision.querySelectorAll("[data-decide]").forEach((button) => {
    button.addEventListener("click", () => {
      post(`/api/loans/${loanId}/decision`, {
        approve: button.dataset.decide === "1",
        note: decision.note.value.trim() || null,
      });
    });
  });
}

const handover = document.getElementById("handover");
if (handover) {
  handover.addEventListener("click", () =>
    post(`/api/loans/${handover.dataset.loan}/handover`));
}

const returnForm = document.getElementById("return-form");
if (returnForm) {
  returnForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const lines = [...returnForm.querySelectorAll("[data-item]")].map((select) => ({
      item_id: Number(select.dataset.item),
      condition: select.value,
    }));
    post(`/api/loans/${returnForm.dataset.loan}/return`, { lines });
  });
}
