const dataNode = document.getElementById("items-data");
const items = dataNode ? JSON.parse(dataNode.textContent) : [];
const lines = document.getElementById("loan-lines");
const note = document.getElementById("loan-note");
const form = document.getElementById("loan-form");

function addLine() {
  if (!lines) return;
  const row = document.createElement("div");
  row.className = "form-grid";
  const select = document.createElement("select");
  select.name = "item";
  select.required = true;
  select.setAttribute("aria-label", "Barang");
  items.forEach((item) => {
    const option = document.createElement("option");
    option.value = item.id;
    option.textContent = `${item.name} (stok ${item.stock_total})`;
    select.append(option);
  });
  const qty = document.createElement("input");
  qty.name = "quantity";
  qty.type = "number";
  qty.min = "1";
  qty.value = "1";
  qty.required = true;
  qty.setAttribute("aria-label", "Jumlah");
  row.append(select, qty);
  lines.append(row);
}

const addLineButton = document.getElementById("add-line");
if (addLineButton) addLineButton.addEventListener("click", addLine);

if (form) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const loanDate = form.loan_date.value;
    const returnDate = form.return_date.value;
    const data = [...lines.querySelectorAll("select[name=item]")].map((select, index) => ({
      item_id: Number(select.value),
      quantity: Number(lines.querySelectorAll("input[name=quantity]")[index].value),
    }));
    if (!data.length) {
      setNote(note, "Tambahkan minimal satu barang.", true);
      return;
    }
    try {
      await api("/api/loans", {
        method: "POST",
        body: JSON.stringify({ loan_date: loanDate, return_date: returnDate, lines: data }),
      });
      window.location.reload();
    } catch (error) {
      setNote(note, error.message, true);
    }
  });
  addLine();
}
