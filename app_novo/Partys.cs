using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Text;
using System.Web.Script.Serialization;
namespace HunteraHub
{
    // Uma party = um grupo de contas que um bot comanda. Guardado em partys.json (nome editável, contas de cada uma).
    public class PartyHub
    {
        public string id, nome, bot;                    // bot: "principal" (bot_hub.py), "farm" (bot_farm.py) ou "" (ainda sem bot)
        public List<string> contas = new List<string>();
    }

    public class PartysHub
    {
        public readonly List<PartyHub> lista = new List<PartyHub>();
        public string ativa = "principal";
        readonly string arquivo;

        public PartysHub(string arquivo, IEnumerable<string> contasHuntera)
        {
            this.arquivo = arquivo;
            var existentes = contasHuntera.ToList();
            try
            {
                var d = new JavaScriptSerializer().DeserializeObject(File.ReadAllText(arquivo, Encoding.UTF8)) as Dictionary<string, object>;
                foreach (Dictionary<string, object> p in (object[])d["partys"])
                    lista.Add(new PartyHub { id = (string)p["id"], nome = (string)p["nome"], bot = p.ContainsKey("bot") ? (string)p["bot"] : "",
                        contas = ((object[])p["contas"]).Cast<string>().ToList() });
                if (d.ContainsKey("ativa")) ativa = (string)d["ativa"];
            }
            catch (Exception) { lista.Clear(); }
            if (lista.Count == 0)
            {
                lista.Add(new PartyHub { id = "principal", nome = "Party 1", bot = "principal", contas = new List<string> { "EK", "RP", "ED", "MS" }.Where(existentes.Contains).ToList() });
                if (existentes.Contains("FARM")) lista.Add(new PartyHub { id = "secundaria", nome = "Party 2", bot = "farm", contas = new List<string> { "FARM" }.Where(existentes.Contains).ToList() });
            }
            // conta nova (ou que sumiu): a nova vai para a primeira party; a que não existe mais sai
            foreach (var p in lista) p.contas.RemoveAll(c => !existentes.Contains(c));
            foreach (var c in existentes) if (PartyDe(c) == null) lista[0].contas.Add(c);
            if (lista.All(p => p.id != ativa)) ativa = lista[0].id;
        }

        public PartyHub Ativa { get { return lista.First(p => p.id == ativa); } }

        public PartyHub PartyDe(string conta) { return lista.FirstOrDefault(p => p.contas.Contains(conta)); }

        public PartyHub Nova()
        {
            int n = lista.Count + 1;
            while (lista.Any(p => p.nome == "Party " + n)) n++;
            // excluiu a da FARM e criou outra: ela volta a ter o bot da FARM
            bool farmSemBot = lista.All(p => p.bot != "farm") && lista.Any(p => p.contas.Contains("FARM"));
            var nova = new PartyHub { id = "p" + DateTime.Now.Ticks, nome = "Party " + n, bot = farmSemBot ? "farm" : "" };
            lista.Add(nova);
            return nova;
        }

        // a principal nunca sai; as contas que sobrarem na excluída passam para ela
        public bool Excluir(PartyHub p)
        {
            if (lista.Count < 2 || p.bot == "principal") return false;
            lista.Remove(p);
            var destino = lista.FirstOrDefault(x => x.bot == "principal") ?? lista[0];
            destino.contas.AddRange(p.contas);
            ativa = destino.id;
            return true;
        }

        public void Mover(string conta, PartyHub destino)
        {
            foreach (var p in lista) p.contas.Remove(conta);
            destino.contas.Add(conta);
        }

        public void Salvar()
        {
            try
            {
                var ps = lista.Select(p => (object)new Dictionary<string, object> { { "id", p.id }, { "nome", p.nome }, { "bot", p.bot },
                    { "contas", p.contas.Cast<object>().ToArray() } }).ToArray();
                File.WriteAllText(arquivo, new JavaScriptSerializer().Serialize(new Dictionary<string, object> { { "partys", ps }, { "ativa", ativa } }), new UTF8Encoding(false));
            }
            catch (Exception) { }
        }
    }
}
