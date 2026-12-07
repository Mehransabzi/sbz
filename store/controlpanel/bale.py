import logging
from functools import partial

import requests
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import BaleConfiguration

logger = logging.getLogger(__name__)


def send_message(config, text):
    if not config:
        return False
    try:
        token = config.get_token()
        if not token or not config.chat_id:
            return False
        response = requests.post(
            f"https://tapi.bale.ai/bot{token}/sendMessage",
            json={"chat_id": config.chat_id, "text": text},
            timeout=(2, 3), allow_redirects=False,
        )
        if response.status_code != 200 or response.json().get("ok") is not True:
            logger.warning("Bale message rejected (HTTP %s)", response.status_code)
            return False
        return True
    except Exception as error:
        logger.warning("Bale message failed (%s)", type(error).__name__)
        return False


def notify_order(using, number, customer, phone, total):
    config = BaleConfiguration.objects.using(using).filter(pk=1).first()
    amount = f"{total:,.2f}".rstrip("0").rstrip(".")
    send_message(config, f"سفارش جدید: {number}\nمشتری: {customer}\nموبایل: {phone}\nمبلغ کل: {amount} ریال")


@receiver(post_save, sender="orders.Order", dispatch_uid="panel.bale.new_order")
def order_created(sender, instance, created, raw, using, **kwargs):
    if created and not raw:
        callback = partial(notify_order, using, instance.order_number, instance.customer_name, instance.phone, instance.total)
        transaction.on_commit(callback, using=using, robust=True)
