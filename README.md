# spotforecast.eu for Home Assistant

Electricity spot prices for the next 7 days: market prices as far as the auction has set them,
a forecast beyond that. 35 European bidding zones.

I'm Jan, a freelancer, and I run [spotforecast.eu](https://spotforecast.eu). You can look at the
[forecast chart](https://spotforecast.eu/en/forecast) without signing up.

🇨🇿 [Česky níže](#česky)

## Installation

Home Assistant 2026.11 or newer, where the Marketplace is built in:

1. **Settings → Marketplace → Add from link**, paste
   `https://github.com/jan-mucha/ha-spotforecast` and confirm. The first time, Home Assistant asks
   you to connect GitHub.
2. Open **spotforecast.eu** in the list and select **Install**. The setup opens by itself.
3. [Sign up](https://spotforecast.eu/en/signup), create an API key in your account, paste it and
   pick your zone.

Home Assistant 2026.3 to 2026.10 with [HACS](https://hacs.xyz): add the same address under
⋮ → **Custom repositories** as type **Integration**, download it, restart Home Assistant and add
spotforecast.eu under **Settings → Devices & services**.

## What you get

| Sensor | Meaning |
|---|---|
| Current price | Price of this hour. The attribute `prices` lists every hour ahead with `start`, `end`, `price` and `origin` (`market` or `forecast`). |
| Cheapest window start | When the cheapest consecutive hours start. Attributes: `end`, `average_price`, `contains_forecast`. Once a window begins, the sensor keeps it until it ends. |
| Forecast issued | When the forecast was made. |

By default you see the plain market price in EUR/kWh. Under **Configure** you can set:

- currency and exchange rate (a fixed number, it does not update itself)
- a surcharge per kWh and VAT, to get close to the price you really pay
- length of the cheapest window (3 hours) and how many days ahead to search (3 days)

`Final price = (market price × exchange rate + surcharge) × (1 + VAT)`

The integration asks the API once an hour, which is well within the daily limit.

## Start something in the cheapest hours

```yaml
automation:
  - alias: Charge in the cheapest window
    triggers:
      - trigger: time
        at: sensor.spot_price_cz_cheapest_window_start
    actions:
      - action: switch.turn_on
        target:
          entity_id: switch.charger
```

Entity names depend on your zone and language, so check yours first. The window can still move while
it is ahead, because a new forecast comes out every day.

## Good to know

- It is a forecast and it is wrong at times, mostly on days with extreme prices. Older forecasts can
  be compared with the real prices in the chart on the website.
- Prices are hourly.
- It is free for now. If I ever introduce a small fee to cover the running costs, I will announce it
  in advance.
- Market data come from the ENTSO-E Transparency Platform.

Found a problem or missing something? [Open an issue](https://github.com/jan-mucha/ha-spotforecast/issues).

---

## Česky

Spotové ceny elektřiny na 7 dní dopředu: ceny z trhu, dokud jsou známé, a dál předpověď. Celkem 35
evropských cenových zón včetně Česka a Slovenska.

Jmenuju se Honza, jsem freelancer a provozuji [spotforecast.eu](https://spotforecast.eu/cs).
[Graf s předpovědí](https://spotforecast.eu/cs/forecast?zone=CZ) si prohlédnete i bez registrace.

### Instalace

Home Assistant 2026.11 a novější, kde je Marketplace přímo součástí:

1. **Nastavení → Marketplace → Přidat z odkazu**, vložte
   `https://github.com/jan-mucha/ha-spotforecast` a potvrďte. Poprvé vás Home Assistant vyzve
   k připojení GitHubu.
2. V seznamu otevřete **spotforecast.eu** a zvolte **Nainstalovat**. Nastavení se otevře samo.
3. [Zaregistrujte se](https://spotforecast.eu/cs/signup), v účtu si vytvořte klíč k API, vložte ho
   a vyberte zónu.

Home Assistant 2026.3 až 2026.10 s [HACS](https://hacs.xyz): přidejte stejnou adresu přes
⋮ → **Vlastní repozitáře** jako typ **Integrace**, stáhněte ji, restartujte Home Assistant a přidejte
spotforecast.eu v **Nastavení → Zařízení a služby**.

### Ceny v korunách

Ve výchozím stavu vidíte čistou tržní cenu v EUR/kWh. V nastavení integrace si zvolte měnu `CZK`,
kurz (třeba 24,5; sám se neaktualizuje) a případně přirážku za distribuci a DPH.

Je to zatím zdarma. Kdybych někdy zavedl malý poplatek na provoz, dám vědět předem.
