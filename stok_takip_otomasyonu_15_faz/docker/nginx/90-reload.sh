#!/bin/sh
# Yenilenen sertifika en geç altı saatte devreye girer
(while sleep 21600; do nginx -s reload; done) &
