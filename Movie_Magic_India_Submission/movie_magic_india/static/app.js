document.addEventListener("DOMContentLoaded",()=>{
  const form=document.getElementById("bookingForm");
  if(!form)return;
  const price=Number(document.querySelector(".text-secondary")?.textContent.match(/₹(\d+)/)?.[1]||0);
  const boxes=[...form.querySelectorAll('input[name="seats"]')];
  const count=document.getElementById("seatCount"), total=document.getElementById("totalPrice");
  function update(){const n=boxes.filter(b=>b.checked).length;count.textContent=n;total.textContent="₹"+(n*price).toLocaleString("en-IN");}
  boxes.forEach(b=>b.addEventListener("change",update));
  const date=document.getElementById("showDate");
  if(date){const today=new Date();const local=new Date(today.getTime()-today.getTimezoneOffset()*60000).toISOString().slice(0,10);date.min=local;date.value=local;}
  form.addEventListener("submit",e=>{if(!boxes.some(b=>b.checked)){e.preventDefault();alert("Please select at least one seat.");}});
});
