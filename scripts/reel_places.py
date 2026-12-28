"""Resolve place names to coordinates for Travel Map Reels. Created by Somnath Luitel.

Lookups happen in this order: the person's own places.csv, earlier online results in the
local cache, the built-in city list below, then OpenStreetMap Nominatim only when the
person opts in with --lookup online. Built-in coordinates are approximate city centers.
Airport codes resolve to the city they serve, not the runway.
"""
from __future__ import annotations
import csv
import json
import time
import unicodedata
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fetch_map import cache_dir

OSM_CREDIT = "Place lookup © OpenStreetMap contributors, ODbL. https://www.openstreetmap.org/copyright"
AGENT = "travel-map-reels/1.1 (+https://github.com/shreesomnath/travel_map_reels)"

# name;country;lat;lon;aliases separated by commas
BUILT_IN = """
New York;United States;40.7128;-74.0060;NYC,New York City,JFK,LGA,EWR,Manhattan
Los Angeles;United States;34.0522;-118.2437;LA,LAX
Chicago;United States;41.8781;-87.6298;ORD,MDW
Houston;United States;29.7604;-95.3698;IAH,HOU
Phoenix;United States;33.4484;-112.0740;PHX
Philadelphia;United States;39.9526;-75.1652;PHL,Philly
San Antonio;United States;29.4241;-98.4936;SAT
San Diego;United States;32.7157;-117.1611;SAN
Dallas;United States;32.7767;-96.7970;DFW,DAL
Austin;United States;30.2672;-97.7431;AUS
San Francisco;United States;37.7749;-122.4194;SF,SFO
San Jose;United States;37.3382;-121.8863;SJC
Seattle;United States;47.6062;-122.3321;SEA
Portland;United States;45.5152;-122.6784;PDX,Portland Oregon
Portland Maine;United States;43.6591;-70.2568;PWM
Denver;United States;39.7392;-104.9903;DEN
Las Vegas;United States;36.1699;-115.1398;LAS,Vegas
Salt Lake City;United States;40.7608;-111.8910;SLC
Boston;United States;42.3601;-71.0589;BOS
Washington;United States;38.9072;-77.0369;Washington DC,DC,DCA,IAD
Baltimore;United States;39.2904;-76.6122;BWI
Atlanta;United States;33.7490;-84.3880;ATL
Miami;United States;25.7617;-80.1918;MIA
Orlando;United States;28.5383;-81.3792;MCO
Tampa;United States;27.9506;-82.4572;TPA
New Orleans;United States;29.9511;-90.0715;MSY,NOLA
Nashville;United States;36.1627;-86.7816;BNA
Memphis;United States;35.1495;-90.0490;MEM
Louisville;United States;38.2527;-85.7585;SDF
Bowling Green;United States;36.9685;-86.4808;BWG
Lexington;United States;38.0406;-84.5037;LEX
Cincinnati;United States;39.1031;-84.5120;CVG
Columbus;United States;39.9612;-82.9988;CMH
Cleveland;United States;41.4993;-81.6944;CLE
Detroit;United States;42.3314;-83.0458;DTW
Indianapolis;United States;39.7684;-86.1581;IND
St Louis;United States;38.6270;-90.1994;STL,Saint Louis
Kansas City;United States;39.0997;-94.5786;MCI
Minneapolis;United States;44.9778;-93.2650;MSP
Milwaukee;United States;43.0389;-87.9065;MKE
Pittsburgh;United States;40.4406;-79.9959;PIT
Charlotte;United States;35.2271;-80.8431;CLT
Raleigh;United States;35.7796;-78.6382;RDU
Charleston;United States;32.7765;-79.9311;CHS
Savannah;United States;32.0809;-81.0912;SAV
Sacramento;United States;38.5816;-121.4944;SMF
Albuquerque;United States;35.0844;-106.6504;ABQ
Honolulu;United States;21.3069;-157.8583;HNL
Anchorage;United States;61.2181;-149.9003;ANC
Niagara Falls;United States;43.0962;-79.0377;
Grand Canyon;United States;36.0544;-112.1401;Grand Canyon Village
Yellowstone;United States;44.4280;-110.5885;Yellowstone National Park
Toronto;Canada;43.6532;-79.3832;YYZ
Montreal;Canada;45.5017;-73.5673;YUL
Vancouver;Canada;49.2827;-123.1207;YVR
Calgary;Canada;51.0447;-114.0719;YYC
Ottawa;Canada;45.4215;-75.6972;YOW
Quebec City;Canada;46.8139;-71.2080;YQB
Banff;Canada;51.1784;-115.5708;
Mexico City;Mexico;19.4326;-99.1332;MEX,CDMX
Cancun;Mexico;21.1619;-86.8515;CUN
Guadalajara;Mexico;20.6597;-103.3496;GDL
Havana;Cuba;23.1136;-82.3666;HAV
San Juan;Puerto Rico;18.4655;-66.1057;SJU
Panama City;Panama;8.9824;-79.5199;PTY
San Jose;Costa Rica;9.9281;-84.0907;SJO
Bogota;Colombia;4.7110;-74.0721;BOG
Medellin;Colombia;6.2442;-75.5812;MDE
Cartagena;Colombia;10.3910;-75.4794;CTG
Lima;Peru;-12.0464;-77.0428;LIM
Cusco;Peru;-13.5320;-71.9675;CUZ,Cuzco
Machu Picchu;Peru;-13.1631;-72.5450;
Quito;Ecuador;-0.1807;-78.4678;UIO
Santiago;Chile;-33.4489;-70.6693;SCL
Buenos Aires;Argentina;-34.6037;-58.3816;EZE,AEP
Rio de Janeiro;Brazil;-22.9068;-43.1729;Rio,GIG
Sao Paulo;Brazil;-23.5505;-46.6333;GRU
Montevideo;Uruguay;-34.9011;-56.1645;MVD
La Paz;Bolivia;-16.4897;-68.1193;LPB
London;United Kingdom;51.5074;-0.1278;LHR,LGW,STN,LON
Manchester;United Kingdom;53.4808;-2.2426;MAN
Edinburgh;United Kingdom;55.9533;-3.1883;EDI
Glasgow;United Kingdom;55.8642;-4.2518;GLA
Liverpool;United Kingdom;53.4084;-2.9916;LPL
Oxford;United Kingdom;51.7520;-1.2577;
Cambridge;United Kingdom;52.2053;0.1218;
Bath;United Kingdom;51.3811;-2.3590;
Belfast;United Kingdom;54.5973;-5.9301;BFS
Dublin;Ireland;53.3498;-6.2603;DUB
Paris;France;48.8566;2.3522;CDG,ORY
Nice;France;43.7102;7.2620;NCE
Lyon;France;45.7640;4.8357;LYS
Marseille;France;43.2965;5.3698;MRS
Bordeaux;France;44.8378;-0.5792;BOD
Monaco;Monaco;43.7384;7.4246;Monte Carlo
Amsterdam;Netherlands;52.3676;4.9041;AMS
Rotterdam;Netherlands;51.9244;4.4777;RTM
Brussels;Belgium;50.8503;4.3517;BRU
Bruges;Belgium;51.2093;3.2247;Brugge
Luxembourg;Luxembourg;49.6116;6.1319;LUX
Berlin;Germany;52.5200;13.4050;BER
Munich;Germany;48.1351;11.5820;MUC,Muenchen,Munchen
Frankfurt;Germany;50.1109;8.6821;FRA
Hamburg;Germany;53.5511;9.9937;HAM
Cologne;Germany;50.9375;6.9603;CGN,Koln
Zurich;Switzerland;47.3769;8.5417;ZRH
Geneva;Switzerland;46.2044;6.1432;GVA
Interlaken;Switzerland;46.6863;7.8632;
Vienna;Austria;48.2082;16.3738;VIE,Wien
Salzburg;Austria;47.8095;13.0550;SZG
Prague;Czechia;50.0755;14.4378;PRG,Praha
Budapest;Hungary;47.4979;19.0402;BUD
Warsaw;Poland;52.2297;21.0122;WAW
Krakow;Poland;50.0647;19.9450;KRK
Copenhagen;Denmark;55.6761;12.5683;CPH
Stockholm;Sweden;59.3293;18.0686;ARN
Oslo;Norway;59.9139;10.7522;OSL
Bergen;Norway;60.3913;5.3221;BGO
Tromso;Norway;69.6492;18.9553;TOS
Helsinki;Finland;60.1699;24.9384;HEL
Reykjavik;Iceland;64.1466;-21.9426;KEF
Tallinn;Estonia;59.4370;24.7536;TLL
Riga;Latvia;56.9496;24.1052;RIX
Vilnius;Lithuania;54.6872;25.2797;VNO
Madrid;Spain;40.4168;-3.7038;MAD
Barcelona;Spain;41.3851;2.1734;BCN
Seville;Spain;37.3891;-5.9845;SVQ,Sevilla
Valencia;Spain;39.4699;-0.3763;VLC
Granada;Spain;37.1773;-3.5986;GRX
Malaga;Spain;36.7213;-4.4214;AGP
Palma;Spain;39.5696;2.6502;PMI,Palma de Mallorca,Mallorca
Ibiza;Spain;38.9067;1.4206;IBZ
Lisbon;Portugal;38.7223;-9.1393;LIS,Lisboa
Porto;Portugal;41.1579;-8.6291;OPO,Oporto
Faro;Portugal;37.0194;-7.9304;FAO
Rome;Italy;41.9028;12.4964;FCO,Roma
Milan;Italy;45.4642;9.1900;MXP,LIN,Milano
Venice;Italy;45.4408;12.3155;VCE,Venezia
Florence;Italy;43.7696;11.2558;FLR,Firenze
Naples;Italy;40.8518;14.2681;NAP,Napoli
Pisa;Italy;43.7228;10.4017;PSA
Bologna;Italy;44.4949;11.3426;BLQ
Turin;Italy;45.0703;7.6869;TRN,Torino
Amalfi;Italy;40.6340;14.6027;Amalfi Coast
Palermo;Italy;38.1157;13.3615;PMO
Athens;Greece;37.9838;23.7275;ATH
Santorini;Greece;36.3932;25.4615;JTR,Thira,Fira
Mykonos;Greece;37.4467;25.3289;JMK
Thessaloniki;Greece;40.6401;22.9444;SKG
Istanbul;Turkey;41.0082;28.9784;IST,SAW
Cappadocia;Turkey;38.6431;34.8289;Goreme
Antalya;Turkey;36.8969;30.7133;AYT
Dubrovnik;Croatia;42.6507;18.0944;DBV
Split;Croatia;43.5081;16.4402;SPU
Zagreb;Croatia;45.8150;15.9819;ZAG
Ljubljana;Slovenia;46.0569;14.5058;LJU
Belgrade;Serbia;44.7866;20.4489;BEG
Bucharest;Romania;44.4268;26.1025;OTP
Sofia;Bulgaria;42.6977;23.3219;SOF
Valletta;Malta;35.8989;14.5146;MLA,Malta
Kyiv;Ukraine;50.4501;30.5234;KBP,Kiev
Moscow;Russia;55.7558;37.6173;SVO
Saint Petersburg;Russia;59.9311;30.3609;LED,St Petersburg
Dubai;United Arab Emirates;25.2048;55.2708;DXB
Abu Dhabi;United Arab Emirates;24.4539;54.3773;AUH
Doha;Qatar;25.2854;51.5310;DOH
Riyadh;Saudi Arabia;24.7136;46.6753;RUH
Jeddah;Saudi Arabia;21.4858;39.1925;JED
Tel Aviv;Israel;32.0853;34.7818;TLV
Jerusalem;Israel;31.7683;35.2137;
Amman;Jordan;31.9454;35.9284;AMM
Petra;Jordan;30.3285;35.4444;
Beirut;Lebanon;33.8938;35.5018;BEY
Muscat;Oman;23.5880;58.3829;MCT
Tehran;Iran;35.6892;51.3890;IKA
Cairo;Egypt;30.0444;31.2357;CAI
Luxor;Egypt;25.6872;32.6396;LXR
Marrakesh;Morocco;31.6295;-7.9811;RAK,Marrakech
Casablanca;Morocco;33.5731;-7.5898;CMN
Fes;Morocco;34.0181;-5.0078;FEZ,Fez
Tunis;Tunisia;36.8065;10.1815;TUN
Nairobi;Kenya;-1.2921;36.8219;NBO
Zanzibar;Tanzania;-6.1659;39.2026;ZNZ
Dar es Salaam;Tanzania;-6.7924;39.2083;DAR
Addis Ababa;Ethiopia;9.0300;38.7400;ADD
Kigali;Rwanda;-1.9441;30.0619;KGL
Kampala;Uganda;0.3476;32.5825;EBB
Lagos;Nigeria;6.5244;3.3792;LOS
Accra;Ghana;5.6037;-0.1870;ACC
Dakar;Senegal;14.7167;-17.4677;DSS
Johannesburg;South Africa;-26.2041;28.0473;JNB,Joburg
Cape Town;South Africa;-33.9249;18.4241;CPT
Durban;South Africa;-29.8587;31.0218;DUR
Victoria Falls;Zimbabwe;-17.9243;25.8572;VFA
Windhoek;Namibia;-22.5609;17.0658;WDH
Antananarivo;Madagascar;-18.8792;47.5079;TNR
Port Louis;Mauritius;-20.1609;57.5012;MRU,Mauritius
Kathmandu;Nepal;27.7172;85.3240;KTM
Pokhara;Nepal;28.2096;83.9856;PKR
Lalitpur;Nepal;27.6588;85.3247;Patan
Bhaktapur;Nepal;27.6710;85.4298;
Chitwan;Nepal;27.5291;84.3542;Sauraha
Bharatpur;Nepal;27.6833;84.4333;BHR
Lumbini;Nepal;27.4840;83.2760;
Butwal;Nepal;27.7006;83.4483;
Bhairahawa;Nepal;27.5050;83.4500;BWA,Siddharthanagar
Biratnagar;Nepal;26.4525;87.2718;BIR
Dharan;Nepal;26.8125;87.2833;
Janakpur;Nepal;26.7288;85.9263;JKR
Nepalgunj;Nepal;28.0500;81.6167;KEP
Dhangadhi;Nepal;28.6833;80.6000;DHI
Lukla;Nepal;27.6870;86.7314;LUA
Namche Bazaar;Nepal;27.8046;86.7101;Namche
Everest Base Camp;Nepal;28.0026;86.8528;EBC
Delhi;India;28.6139;77.2090;DEL,New Delhi
Mumbai;India;19.0760;72.8777;BOM,Bombay
Bangalore;India;12.9716;77.5946;BLR,Bengaluru
Kolkata;India;22.5726;88.3639;CCU,Calcutta
Chennai;India;13.0827;80.2707;MAA,Madras
Hyderabad;India;17.3850;78.4867;HYD
Jaipur;India;26.9124;75.7873;JAI
Agra;India;27.1767;78.0081;Taj Mahal
Varanasi;India;25.3176;82.9739;VNS
Goa;India;15.2993;74.1240;GOI
Kochi;India;9.9312;76.2673;COK,Cochin
Darjeeling;India;27.0410;88.2663;
Leh;India;34.1526;77.5771;IXL
Thimphu;Bhutan;27.4728;89.6390;
Paro;Bhutan;27.4305;89.4133;PBH
Dhaka;Bangladesh;23.8103;90.4125;DAC
Colombo;Sri Lanka;6.9271;79.8612;CMB
Male;Maldives;4.1755;73.5093;MLE,Maldives
Karachi;Pakistan;24.8607;67.0011;KHI
Lahore;Pakistan;31.5204;74.3587;LHE
Islamabad;Pakistan;33.6844;73.0479;ISB
Tashkent;Uzbekistan;41.2995;69.2401;TAS
Samarkand;Uzbekistan;39.6270;66.9750;SKD
Almaty;Kazakhstan;43.2220;76.8512;ALA
Beijing;China;39.9042;116.4074;PEK,PKX,Peking
Shanghai;China;31.2304;121.4737;PVG,SHA
Guangzhou;China;23.1291;113.2644;CAN
Shenzhen;China;22.5431;114.0579;SZX
Chengdu;China;30.5728;104.0668;CTU,TFU
Xian;China;34.3416;108.9398;XIY
Guilin;China;25.2736;110.2900;KWL
Lhasa;China;29.6520;91.1721;LXA
Hong Kong;Hong Kong;22.3193;114.1694;HKG
Macau;Macau;22.1987;113.5439;MFM
Taipei;Taiwan;25.0330;121.5654;TPE
Tokyo;Japan;35.6762;139.6503;HND,NRT
Kyoto;Japan;35.0116;135.7681;
Osaka;Japan;34.6937;135.5023;KIX,ITM
Nara;Japan;34.6851;135.8048;
Hiroshima;Japan;34.3853;132.4553;HIJ
Sapporo;Japan;43.0618;141.3545;CTS
Fukuoka;Japan;33.5904;130.4017;FUK
Naha;Japan;26.2124;127.6809;OKA,Okinawa
Seoul;South Korea;37.5665;126.9780;ICN,GMP
Busan;South Korea;35.1796;129.0756;PUS
Jeju;South Korea;33.4996;126.5312;CJU
Ulaanbaatar;Mongolia;47.8864;106.9057;UBN
Bangkok;Thailand;13.7563;100.5018;BKK,DMK
Chiang Mai;Thailand;18.7883;98.9853;CNX
Phuket;Thailand;7.8804;98.3923;HKT
Krabi;Thailand;8.0863;98.9063;KBV
Hanoi;Vietnam;21.0278;105.8342;HAN
Ho Chi Minh City;Vietnam;10.8231;106.6297;SGN,Saigon
Da Nang;Vietnam;16.0544;108.2022;DAD
Hoi An;Vietnam;15.8801;108.3380;
Ha Long Bay;Vietnam;20.9101;107.1839;Halong Bay
Siem Reap;Cambodia;13.3671;103.8448;REP,Angkor Wat
Phnom Penh;Cambodia;11.5564;104.9282;PNH
Vientiane;Laos;17.9757;102.6331;VTE
Luang Prabang;Laos;19.8856;102.1347;LPQ
Yangon;Myanmar;16.8409;96.1735;RGN
Kuala Lumpur;Malaysia;3.1390;101.6869;KUL,KL
Penang;Malaysia;5.4141;100.3288;PEN,George Town
Langkawi;Malaysia;6.3500;99.8000;LGK
Singapore;Singapore;1.3521;103.8198;SIN
Jakarta;Indonesia;-6.2088;106.8456;CGK
Bali;Indonesia;-8.4095;115.1889;
Denpasar;Indonesia;-8.6705;115.2126;DPS
Ubud;Indonesia;-8.5069;115.2625;
Yogyakarta;Indonesia;-7.7956;110.3695;JOG,YIA
Manila;Philippines;14.5995;120.9842;MNL
Cebu;Philippines;10.3157;123.8854;CEB
Boracay;Philippines;11.9674;121.9248;
El Nido;Philippines;11.1956;119.4075;
Sydney;Australia;-33.8688;151.2093;SYD
Melbourne;Australia;-37.8136;144.9631;MEL
Brisbane;Australia;-27.4698;153.0251;BNE
Perth;Australia;-31.9505;115.8605;PER
Adelaide;Australia;-34.9285;138.6007;ADL
Cairns;Australia;-16.9186;145.7781;CNS
Gold Coast;Australia;-28.0167;153.4000;OOL
Hobart;Australia;-42.8821;147.3272;HBA
Darwin;Australia;-12.4634;130.8456;DRW
Uluru;Australia;-25.3444;131.0369;Ayers Rock
Canberra;Australia;-35.2809;149.1300;CBR
Auckland;New Zealand;-36.8485;174.7633;AKL
Wellington;New Zealand;-41.2865;174.7762;WLG
Queenstown;New Zealand;-45.0312;168.6626;ZQN
Christchurch;New Zealand;-43.5321;172.6362;CHC
Nadi;Fiji;-17.7765;177.4356;NAN,Fiji
Papeete;French Polynesia;-17.5516;-149.5585;PPT,Tahiti
Bora Bora;French Polynesia;-16.5004;-151.7415;BOB
"""


def key(text):
    """Fold case, accents and punctuation so 'São Paulo' matches 'sao paulo'."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = "".join(c if c.isalnum() else " " for c in text.replace("'", "").replace(".", ""))
    return " ".join(text.split())


def _built_in():
    table = {}
    for line in BUILT_IN.strip().splitlines():
        name, country, lat, lon, aliases = line.split(";")
        entry = (float(lat), float(lon), key(country))
        for label in [name, *aliases.split(",")]:
            if label.strip():
                table.setdefault(key(label), []).append(entry)
    return table



class Places:
    """Turns labels such as 'Lisbon', 'LIS' or 'Paris, France' into (lat, lon)."""

    def __init__(self, extra=None, online=False):
        self.table = _built_in()
        self.mine = {}
        self.online = online
        self.used_online = False
        self.cache_file = cache_dir()/"places.json"
        try:
            self.cache = json.loads(self.cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.cache = {}
        if extra:
            with Path(extra).open(encoding="utf-8-sig", newline="") as stream:
                for num, row in enumerate(csv.DictReader(stream), 2):
                    try:
                        self.mine[key(row["name"])] = (float(row["lat"]), float(row["lon"]))
                    except (KeyError, TypeError, ValueError) as e:
                        raise ValueError(f"{extra} row {num} needs name, lat and lon columns") from e
        self._last_request = 0.

    def find(self, label):
        """Return (lat, lon, source) or raise ValueError with a helpful hint."""
        whole = key(label)
        if not whole:
            raise ValueError("Missing place name")
        if whole in self.mine:
            return (*self.mine[whole], "places.csv")
        if whole in self.cache:
            return (*self.cache[whole], "online cache")
        city, _, region = label.partition(",")
        hits = self.table.get(whole) or self.table.get(key(city))
        if hits:
            wanted = key(region)
            match = next((h for h in hits if wanted and wanted in h[2]), hits[0])
            return match[0], match[1], "built-in"
        if self.online:
            return (*self._nominatim(label, whole), "OpenStreetMap")
        raise ValueError(f"Unknown place “{label}”. Add coordinates, list it in places.csv, "
                         "or allow --lookup online")

    def _nominatim(self, label, whole):
        # Respect the public service limit of one request per second.
        time.sleep(max(0., 1.1-(time.monotonic()-self._last_request)))
        url = "https://nominatim.openstreetmap.org/search?" + urlencode(
            dict(q=label, format="jsonv2", limit=1))
        with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=30) as response:
            found = json.loads(response.read(1_000_000))
        self._last_request = time.monotonic()
        if not found:
            raise ValueError(f"OpenStreetMap has no match for “{label}”. Add coordinates instead")
        lat, lon = round(float(found[0]["lat"]), 5), round(float(found[0]["lon"]), 5)
        self.cache[whole] = [lat, lon]
        self.used_online = True
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(json.dumps(self.cache, indent=1, sort_keys=True), encoding="utf-8")
        except OSError:
            pass
        return lat, lon
