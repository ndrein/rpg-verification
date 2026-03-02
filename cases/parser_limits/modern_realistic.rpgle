ctl-opt dftactgrp(*no) option(*srcstmt:*nodebugio);
dcl-f ORDERS keyed usage(*input);
dcl-f INVOICE usage(*output);
dcl-s net packed(11:2);

read ORDERS;
dow not %eof(ORDERS);
  if status <> 'X';
    net = %dec(qty:11:2) * price;
    write INVOICE;
  endif;
  read ORDERS;
enddo;
*inlr = *on;
return;
