using System;
using System.Linq;
using System.Text;
using System.Speech.Synthesis;
using System.Web.Script.Serialization;
class Voice {
 public bool list;
 public string wav,name,text;
 public int rate;
 static void Main(){
 Console.InputEncoding=Console.OutputEncoding=new UTF8Encoding(false);
 var js=new JavaScriptSerializer();
 var q=js.Deserialize<Voice>(Console.In.ReadToEnd());
 using(var s=new SpeechSynthesizer()){
 if(q.list){Console.WriteLine(js.Serialize(s.GetInstalledVoices().Where(v=>v.Enabled).Select(v=>v.VoiceInfo.Name).ToArray()));return;}
 if(!String.IsNullOrEmpty(q.name))s.SelectVoice(q.name);
 s.Rate=q.rate;
 s.SetOutputToWaveFile(q.wav);
 s.Speak(q.text);
 }
 }
}
