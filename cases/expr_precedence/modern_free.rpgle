ctl-opt dftactgrp(*no);
dcl-s t int(10) inz(0);

read ORDERS eof90;
dow eof90 = *off;
  t = cust + qty * price;
  write OUT t;
  read ORDERS eof90;
enddo;
write AUDIT t;
