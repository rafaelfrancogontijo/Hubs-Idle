// Regras puras dos avisos do Hub (sem tela, para poder testar).
using System;
using System.Collections.Generic;

namespace HunteraHub
{
    public static class Regras
    {
        public static string AvisoDaLinha(string linha)
        {
            if (string.IsNullOrEmpty(linha))
            {
                return null;
            }

            // Formato: "dd/mm HH:MM:SS  mensagem"
            // A mensagem começa após o espaço duplo após o timestamp
            int indiceMsg = linha.IndexOf("  ");
            if (indiceMsg == -1 || indiceMsg + 2 >= linha.Length)
            {
                return null;
            }

            string mensagem = linha.Substring(indiceMsg + 2).Trim();

            if (mensagem.StartsWith("MORTE:"))
            {
                return mensagem;
            }
            
            if (mensagem.StartsWith("PARADO"))
            {
                return mensagem;
            }

            if (mensagem.Contains("drop raro:"))
            {
                return mensagem;
            }

            if (mensagem.StartsWith("AVISO:") && mensagem.Contains("acaba em"))
            {
                // Remove "AVISO: " (6 caracteres)
                return mensagem.Substring(6).Trim();
            }

            return null;
        }

        public static List<string> LinhasNovas(string anterior, string atual)
        {
            List<string> resultado = new List<string>();

            if (anterior == null || atual == null)
            {
                return resultado;
            }

            string[] linhasAtual = atual.Split(new char[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
            
            // Criamos um conjunto de linhas do anterior para busca rápida
            // Como é C# 5, usamos List e Contains
            List<string> linhasAnterior = new List<string>();
            string[] partesAnterior = anterior.Split(new char[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
            foreach (string s in partesAnterior)
            {
                string trimado = s.Trim();
                if (trimado.Length > 0)
                {
                    linhasAnterior.Add(trimado);
                }
            }

            foreach (string s in linhasAtual)
            {
                string trimado = s.Trim();
                if (trimado.Length > 0)
                {
                    if (!linhasAnterior.Contains(trimado))
                    {
                        resultado.Add(trimado);
                    }
                }
            }

            return resultado;
        }

        public static string EstadoMidgard(bool tinhaDados, bool temDados)
        {
            if (temDados)
            {
                return "No jogo";
            }
            else if (tinhaDados)
            {
                return "Saiu do jogo";
            }
            else
            {
                return "Fora do jogo";
            }
        }

        public static string FormatarEta(double horas)
        {
            if (horas <= 0 || horas > 200 || double.IsNaN(horas) || double.IsInfinity(horas))
            {
                return "";
            }
            if (horas < 1)
            {
                return "~" + Math.Max(1, (int)Math.Round(horas * 60)) + "m";
            }
            return "~" + (int)horas + "h" + ((int)((horas - (int)horas) * 60)).ToString("00");
        }
    }
}
