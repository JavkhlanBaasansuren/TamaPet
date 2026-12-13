//+------------------------------------------------------------------+
//| TamaPetNotify.mqh — MT5 EA-аас TamaPet тэжээвэр рүү мэдэгдэл     |
//|                                                                  |
//| Тохируулах:                                                      |
//|  1. MT5: Tools -> Options -> Expert Advisors ->                  |
//|     "Allow WebRequest for listed URL" -> http://127.0.0.1:7777    |
//|  2. TAMA_TOKEN-д %APPDATA%\TamaPet\config.json доторх             |
//|     http_api.token утгыг хуулна                                  |
//|  3. EA-даа:  #include "TamaPetNotify.mqh"                        |
//|     OnTradeTransaction()-оос TamaOnTradeTransaction(trans)-г,     |
//|     OnTimer()-оос TamaNewsCheck()-г дуудна                        |
//| Тэмдэглэл: WebRequest нь Strategy Tester дотор ажиллахгүй.        |
//| Энэ файлыг compile хийж туршаагүй — MetaEditor-т шалгаарай.       |
//+------------------------------------------------------------------+
#property strict

input string TAMA_URL   = "http://127.0.0.1:7777";
input string TAMA_TOKEN = "";        // config.json -> http_api.token
input int    TAMA_NEWS_MINUTES = 15; // өндөр ач холбогдолтой мэдээнээс хэдэн минутын өмнө сануулах

string TamaJsonEscape(string s)
  {
   StringReplace(s, "\\", "\\\\");
   StringReplace(s, "\"", "\\\"");
   StringReplace(s, "\n", " ");
   return s;
  }

// kind: "say" | "good" | "bad" | "alert"
bool TamaNotify(string kind, string text)
  {
   if(MQLInfoInteger(MQL_TESTER))
      return false;
   string url     = TAMA_URL + "/" + kind;
   string headers = "Content-Type: application/json\r\nX-TamaPet-Token: " + TAMA_TOKEN + "\r\n";
   string body    = "{\"text\":\"" + TamaJsonEscape(text) + "\"}";
   char data[];
   int n = StringToCharArray(body, data, 0, WHOLE_ARRAY, CP_UTF8);
   if(n > 0)
      ArrayResize(data, n - 1); // төгсгөлийн \0-г хасна
   char result[];
   string resultHeaders;
   ResetLastError();
   int code = WebRequest("POST", url, headers, 3000, data, result, resultHeaders);
   if(code != 200)
     {
      PrintFormat("TamaNotify: HTTP %d, error %d (URL зөвшөөрсөн эсэхийг шалгаарай)", code, GetLastError());
      return false;
     }
   return true;
  }

// Позиц хаагдахад ашиг/алдагдлаар тэжээврийг баярлуулах/гунигтай болгох
void TamaOnTradeTransaction(const MqlTradeTransaction &trans)
  {
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD)
      return;
   if(!HistoryDealSelect(trans.deal))
      return;
   long entry = HistoryDealGetInteger(trans.deal, DEAL_ENTRY);
   if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_OUT_BY)
      return;
   double profit = HistoryDealGetDouble(trans.deal, DEAL_PROFIT)
                 + HistoryDealGetDouble(trans.deal, DEAL_SWAP)
                 + HistoryDealGetDouble(trans.deal, DEAL_COMMISSION);
   string sym    = HistoryDealGetString(trans.deal, DEAL_SYMBOL);
   long reason   = HistoryDealGetInteger(trans.deal, DEAL_REASON);
   string why    = (reason == DEAL_REASON_SL) ? " (стоп лосс)" : (reason == DEAL_REASON_TP ? " (тэйк профит)" : "");
   string text   = StringFormat("%s хаагдлаа%s: %.2f %s", sym, why, profit,
                                AccountInfoString(ACCOUNT_CURRENCY));
   TamaNotify(profit >= 0 ? "good" : "bad", text);
  }

// Өндөр ач холбогдолтой эдийн засгийн мэдээ ойртоход сануулна (OnTimer-оос минут тутам дуудах)
void TamaNewsCheck()
  {
   static ulong warned[];
   datetime now = TimeTradeServer();
   MqlCalendarValue values[];
   if(CalendarValueHistory(values, now, now + TAMA_NEWS_MINUTES * 60) <= 0)
      return;
   for(int i = 0; i < ArraySize(values); i++)
     {
      bool seen = false;
      for(int j = 0; j < ArraySize(warned); j++)
         if(warned[j] == values[i].id) { seen = true; break; }
      if(seen)
         continue;
      MqlCalendarEvent ev;
      if(!CalendarEventById(values[i].event_id, ev) || ev.importance != CALENDAR_IMPORTANCE_HIGH)
         continue;
      MqlCalendarCountry country;
      string cur = CalendarCountryById(ev.country_id, country) ? country.currency : "";
      int mins = (int)((values[i].time - now) / 60);
      TamaNotify("alert", StringFormat("%d минутын дараа мэдээ: %s %s", mins, cur, ev.name));
      int k = ArraySize(warned);
      ArrayResize(warned, k + 1);
      warned[k] = values[i].id;
     }
  }
