"""Catalog transcribed from JR Autotech May 2026 LOFT Brass price list, pages 4-6.
Prices are SRP INR, excluding taxes and freight. No inferred SKUs or discount rates.
"""
FINISHES = {
 'Paint': [('Alvis','Off White'),('Noir','Black Spray'),('Carbone','Gray'),('Luvic','Rose Gold')],
 'Matte': [('Velar','Stainless Steel'),('Argenta','Nickel'),('Auram','Champagne Gold'),('Glaze','Bronze'),('Batman Edition','Blasting Black')],
 'Antique': [('Venera','Brass Lite Antique'),('Fumora','Chocolate Antique'),('Ruvix','Copper Antique'),('Ferron','Graphite Black Antique'),('Foresta','Green Antique')],
 'Glossy': [('Noiric','Glossy Black'),('Luvia','Glossy Rose Gold'),('Auric','Glossy Gold'),('Aureon','French Gold')],
}
# Sequence, modules, name, SRP, details. Literal terminology maintained from the source.
SWITCHES = [
(1,'2M','Brass 1 Plug',5990,'1 plug (10 Amp)'),
(2,'2M','Brass 4 Scenario Switch',14490,'4 scenario switches'),
(3,'2M','Brass 2 Switches',14990,'2 high-load switches (23 Amp)'),
(4,'2M','Brass 1 Curtain',14990,'1 curtain control with calibration'),
(5,'2M','Brass 4 Switches',15490,'4 ON/OFF switches (16 Amp)'),
(6,'2M','Brass 2 Curtain',15490,'2 curtain controls with calibration'),
(7,'2M','Brass 1 Knob',23990,'1 knob'),
(8,'4M','Brass 4 Switch 1 Plug',18490,'4 ON/OFF switches (16 Amp); 1 plug (10 Amp)'),
(9,'4M','Brass 4 Switch 2 Scenario 1 Fan',23490,'4 ON/OFF switches; 2 scenario switches; 1 fan (100 W, four-speed)'),
(10,'4M','Brass 8 Switches',25490,'7 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp)'),
(11,'4M','Brass 6 Switch 1 Wireless Dimmer',25490,'5 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 wireless dimmer'),
(12,'4M','Brass 6 Switch 1 Wireless Curtain',25490,'5 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 wireless curtain'),
(13,'4M','Brass 4 Switch 2 Dimmer',25490,'4 ON/OFF switches (16 Amp); 2 dimmers'),
(14,'4M','Brass 4 Switch 1 Knob',29900,'4 ON/OFF switches (16 Amp); 1 knob'),
(15,'6&8M','Brass 4 Switch 2 Plug',20490,'4 ON/OFF switches (16 Amp); 2 plugs (10 Amp)'),
(16,'6&8M','Brass 4 Switch 2 Scenario 1 Fan 1 Plug',27490,'4 ON/OFF switches (16 Amp); 2 scenarios; 1 fan (100 W); 1 plug (10 Amp)'),
(17,'6&8M','Brass 4 Switch 2 Scenario 2 Fan',28990,'4 ON/OFF switches (16 Amp); 2 scenario switches; fan control (source lists 1 fan; verify)'),
(18,'6&8M','Brass 8 Switch 1 Plug',29990,'7 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 plug (10 Amp)'),
(19,'6&8M','Brass 6 Switch 1 Wireless Dimmer 1 Plug',29990,'5 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 wireless dimmer; 1 plug'),
(20,'6&8M','Brass 6 Switch 1 Wireless Curtain 1 Plug',29990,'5 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 wireless curtain; 1 plug'),
(21,'6&8M','Brass 4 Switch 2 Dimmer 1 Plug',29990,'4 ON/OFF switches (16 Amp); 2 dimmers; 1 plug'),
(22,'6&8M','Brass 10 Switch',30490,'9 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp)'),
(23,'6&8M','Brass 8 Switch 1 Wireless Dimmer',30990,'7 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 wireless dimmer'),
(24,'6&8M','Brass 6 Switch 2 Dimmer',30990,'5 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 2 dimmers'),
(25,'6&8M','Brass 6 Switch 1 Fan 1 Dimmer',30990,'5 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 fan (100 W); 1 dimmer'),
(26,'6&8M','Brass 8 Switch 1 Fan',31490,'7 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 fan (100 W)'),
(27,'6&8M','Brass 8 Switch 1 Wireless Curtain',31490,'7 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 wireless curtain'),
(28,'6&8M','Brass 8 Switch 1 Knob',39900,'7 ON/OFF switches (16 Amp); 1 high-load switch (23 Amp); 1 knob'),
(29,'2M','Brass Hotel Corridor with Room Number Indicator & Bell Switch',19990,'3 indicators + 1 bell switch with room number'),
]
ACCESSORIES = [
(1,'Gateway Controller',40000,'Seamless smart home control'),
(2,'Cool Master Gateway',40000,'Seamless smart home control'),
(3,'IR Blaster (Wired)',10500,'3-point wired IR hub for AC, TV, STB, projector, amplifier'),
(4,'CCT (Dimmer/Tunable) Controller',3250,''),
(5,'Only Dimmable Controller',2750,'Lighting controller'),
(6,'RGB Controller',3750,''),
(7,'1 Channel Dimmer',4600,'BLE Mesh; 90-250V; 150W max resistive load'),
(8,'1 Channel Relay',3600,'BLE Mesh; 16A per channel; 200W LED/1500W resistive'),
(9,'2 Channel Relay',3600,'BLE Mesh; 16A each channel; 200W LED/1500W resistive per load'),
(10,'1 Channel Curtain Relay',3600,'BLE Mesh; 1-channel curtain, 100W'),
(11,'2 Channel Curtain Relay',4700,'BLE Mesh; 2-channel curtain, 100W each'),
(12,' 4 Channel Relay',4700,'BLE Mesh; 4 channels; 200W LED/1500W resistive per load'),
(13,'Remote',9800,'Universal customizable 12-key remote; 36 functions'),
]
# Customer-provided sensor: not part of the supplier's May 2026 brass price list.
SENSOR_PRODUCTS = [
    {
        'id': 'SENSOR-01',
        'series': 'Additional Sensors',
        'category': 'Sensors',
        'modules': '',
        'name': 'Sensors',
        'srp': 2300,
        'description': '',
        'source_page': 0,
    }
]

PRODUCTS = ([{'id':f'LOFT-S{seq:02d}','series':'LOFT Brass BLE Mesh','category':'Switch Panel','modules':mod,'name':name,'srp':price,'description':details,'source_page':4 if seq<=19 else 5} for seq,mod,name,price,details in SWITCHES] +
 [{'id':f'LOFT-A{seq:02d}','series':'LOFT Brass BLE Mesh','category':'Accessory','modules':'','name':name,'srp':price,'description':details,'source_page':5 if seq<=2 else 6} for seq,name,price,details in ACCESSORIES] + SENSOR_PRODUCTS)
PRODUCT_MAP = {p['id']:p for p in PRODUCTS}
