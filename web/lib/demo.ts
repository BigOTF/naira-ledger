// Synthetic example sent through the same pipeline as a user-selected file.
export function sampleStatement() {
  const csv = `Date,Description,Amount,Balance
01/10/2025,NIP SALARY OCTOBER,450000,450000.00
02/10/2025,TRF Apartment rent,-120000,330000.00
03/10/2025,POS Market Street Supermarket,-34500.75,295499.25
04/10/2025,WEB Bolt ride,-6400,289099.25
04/10/2025,WEB Bolt ride,-6400,282699.25
05/10/2025,USSD Data bundle,-15000,267699.25
07/10/2025,POS Sunrise Pharmacy,-12450,255249.25
09/10/2025,POS Island Cafe,-8750,246499.25
10/10/2025,TRF Project payment,65000,311499.25
11/10/2025,Account maintenance fee,-250,311249.25
12/10/2025,Uber ride,-4800,306449.25
14/10/2025,TRF Electricity,-18250,288199.25`;
  return new File([csv], "October 2025 · Sample.csv", {type: "text/csv"});
}
