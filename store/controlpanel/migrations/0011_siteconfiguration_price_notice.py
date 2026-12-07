from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("store_controlpanel", "0010_siteconfiguration_ai_api_format_and_more")]

    operations = [
        migrations.AddField(
            model_name="siteconfiguration", name="show_price_notice",
            field=models.BooleanField(default=False, verbose_name="نمایش یادداشت زیر قیمت کالا"),
        ),
        migrations.AddField(
            model_name="siteconfiguration", name="price_notice_text",
            field=models.CharField(
                blank=True, default="قیمت قطعی نیست و ممکن است تغییر کند.", max_length=200,
                help_text="اگر متن را خالی بگذارید، متن پیش‌فرض نمایش داده می‌شود.",
                verbose_name="متن یادداشت قیمت",
            ),
        ),
    ]
