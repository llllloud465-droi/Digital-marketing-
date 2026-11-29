function addSaleRow(){
  const t=document.querySelector("#sale-row-template"), c=document.querySelector("#sale-items");
  if(t&&c){c.insertAdjacentHTML("beforeend",t.innerHTML);updateTotal();}
}
function removeRow(btn){
  if(document.querySelectorAll("#sale-items .sale-row").length>1){btn.closest(".sale-row").remove();updateTotal();}
}
function updateTotal(){
  const el=document.querySelector("#sale-total"); if(!el) return;
  let total=0;
  document.querySelectorAll("#sale-items .sale-row").forEach(row=>{
    const opt=row.querySelector("select").selectedOptions[0];
    total+=parseFloat(opt?.dataset.price||0)*(parseInt(row.querySelector("input").value)||0);
  });
  el.textContent=total.toLocaleString("en-IN",{minimumFractionDigits:2,maximumFractionDigits:2});
}
document.addEventListener("input",e=>{if(e.target.closest("#sale-items"))updateTotal()});
document.addEventListener("change",e=>{if(e.target.closest("#sale-items"))updateTotal()});
document.addEventListener("keydown",e=>{if(e.key==="Escape")document.body.classList.remove("nav-open")});
