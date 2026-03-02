ctl-opt dftactgrp(*no);
dcl-s cnt int(10) inz(0);
dcl-s st int(10) inz(0);

read ORDERS eof90;
if %found(orders) = *on;
  cnt = cnt + 1;
endif;
st = %status(orders);
write OUT cnt st;
