document.addEventListener("submit", (event) => {
  const form = event.target;
  if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
    event.preventDefault();
  }
});

// Keep the end date on or after the start date.
const start = document.getElementById("id_start_date");
const end = document.getElementById("id_end_date");
if (start && end) {
  const sync = () => { end.min = start.value; };
  start.addEventListener("change", sync);
  sync();
}
