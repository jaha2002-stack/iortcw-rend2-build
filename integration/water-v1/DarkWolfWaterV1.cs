using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Security.Cryptography;

public static class DarkWolfWaterV1 {
    const string Overlay = "~zzzz_darkwolf_water_v1.pk3";
    const string Marker = "darkwolf_water_v1/ownership.txt";
    const string Prefix = "textures/liquids/";
    static readonly string[] Targets = {Prefix+"lake_m01", Prefix+"river_m01", Prefix+"water_dam"};
    const string Reference = Prefix+"water_calm2";
    static readonly Encoding Latin = Encoding.GetEncoding(28591);
    static readonly Regex Token = new Regex(@"//[^\r\n]*|/\*[\s\S]*?\*/|""(?:[^""\\]|\\.)*""|[{}]|[^\s{}""]+");
    static readonly Regex WaterName = new Regex(@"(?i)(?:textures/liquids/)(?:lake_m01|river_m01|water_dam|water_calm2)(?![\w./])");
    sealed class Material {
        public string Name, File, Text, Header;
        public int Start, End, FirstStage, LastStage;
        public List<string> Stages = new List<string>();
    }
    static void Require(bool ok, string why) { if (!ok) throw new InvalidDataException(why); }
    static string Norm(string s) { return s.Replace('\\','/').ToLowerInvariant(); }
    // FS_PathCmp uppercases ASCII before comparing; '_' sorts AFTER 'Z'.
    // A tilde sorts after both, avoiding the usual zzz_ mod priority trap.
    static string Key(string s) {
        if(s.StartsWith("sp_",StringComparison.Ordinal))s="zz"+s.Substring(2);
        return new string(s.Select(ch=>ch>='a'&&ch<='z'?(char)(ch-'a'+'A'):ch).ToArray());
    }
    static string Hash(byte[] a) { using(var sha=SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(a)).Replace("-","").ToLowerInvariant(); }
    static string[] Tokens(string text) { return Token.Matches(text).Cast<Match>().Where(m=>!m.Value.StartsWith("//")&&!m.Value.StartsWith("/*")).Select(m=>m.Value.ToLowerInvariant()).ToArray(); }
    static string Canon(string text) { return String.Join(" ",Tokens(text)); }
    static byte[] Bytes(ZipArchiveEntry e) { using(var s=e.Open())using(var m=new MemoryStream()){s.CopyTo(m);return m.ToArray();} }
    static bool IsScript(string n) { return n.StartsWith("scripts/") && (n.EndsWith(".shader")||n.EndsWith(".mtr")) && n.Length<64; }
    // Exact source precedence: home over base, later pak over earlier, pak over loose.
    // Do not add any .shader entry; the renderer enumerates the original .shader
    // paths and prefers their .mtr twin. This preserves the shader lookup order.
    static Dictionary<string,byte[]> Scan(string[] roots, out HashSet<string> images) {
        var files=new Dictionary<string,byte[]>(StringComparer.OrdinalIgnoreCase);
        images=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach(string root in roots.Distinct(StringComparer.OrdinalIgnoreCase)) {
            if(!Directory.Exists(root)) continue;
            var scriptDir=Path.Combine(root,"scripts");
            if(Directory.Exists(scriptDir))
                foreach(string f in Directory.GetFiles(scriptDir,"*",SearchOption.AllDirectories)){
                    string n="scripts/"+Norm(f.Substring(scriptDir.Length+1));
                    if(IsScript(n))files[n]=File.ReadAllBytes(f);
                }
            string texDir=Path.Combine(root,"textures");
            if(Directory.Exists(texDir))
                foreach(string f in Directory.GetFiles(texDir,"*",SearchOption.AllDirectories))
                    images.Add("textures/"+Norm(f.Substring(texDir.Length+1)));
            foreach(string p in Directory.GetFiles(root,"*").Where(p=>p.EndsWith(".pk3",StringComparison.OrdinalIgnoreCase)&&!Path.GetFileName(p).StartsWith("mp_",StringComparison.OrdinalIgnoreCase)&&!Path.GetFileName(p).Equals(Overlay,StringComparison.OrdinalIgnoreCase)).OrderBy(p=>Key(Path.GetFileName(p)),StringComparer.Ordinal)) {
                using(var z=ZipFile.OpenRead(p)){
                    foreach(var e in z.Entries) {
                        string n=Norm(e.FullName);
                        if(IsScript(n)) files[n]=Bytes(e);
                        if(n.StartsWith("textures/")) images.Add(n);
                    }
                }
            }
        }
        return files;
    }
    static List<Material> Parse(string s,string file) {
        var toks=Token.Matches(s).Cast<Match>().Where(m=>!m.Value.StartsWith("//")&&!m.Value.StartsWith("/*")).ToList();
        var result=new List<Material>(); int i=0;
        while(i<toks.Count){
            Match name=toks[i++]; Require(i<toks.Count && toks[i].Value=="{","Malformed material script: "+file+" near "+name.Value);
            Match opening=toks[i++]; int depth=1,stageStart=-1; var m=new Material {Name=Norm(name.Value), File=file, Start=name.Index};
            while(i<toks.Count && depth>0){
                Match t=toks[i++];
                if(t.Value=="{"){
                    if(depth==1)stageStart=t.Index;
                    depth++;
                }else if(t.Value=="}"){
                    depth--;
                    if(depth==1 && stageStart>=0){
                        if(m.Stages.Count==0)m.FirstStage=stageStart;
                        m.LastStage=t.Index+t.Length;
                        m.Stages.Add(s.Substring(stageStart,m.LastStage-stageStart));stageStart=-1;
                    }
                    if(depth==0){m.End=t.Index+t.Length;break;}
                }
            }
            Require(depth==0,"Unbalanced material script: "+file);
            m.Text=s.Substring(m.Start,m.End-m.Start);
            if(m.Stages.Count>0)m.Header=s.Substring(opening.Index+1,m.FirstStage-opening.Index-1);
            result.Add(m);
        }
        return result;
    }
    static Dictionary<string,List<Material>> Effective(Dictionary<string,byte[]> files) {
        var all=new Dictionary<string,List<Material>>(StringComparer.OrdinalIgnoreCase);
        foreach(string sh in files.Keys.Where(n=>n.EndsWith(".shader",StringComparison.OrdinalIgnoreCase)).ToArray()){
            string mtr=sh.Substring(0,sh.Length-7)+".mtr";
            string path=files.ContainsKey(mtr)&&files[mtr].Length>0?mtr:sh;
            string s=Latin.GetString(files[path]);
            // Only parse files containing water names; untouched files are never copied.
            if(!WaterName.IsMatch(s))continue;
            foreach(var m in Parse(s,path)){
                if(m.Name==Reference || Targets.Contains(m.Name)){
                    List<Material> list;
                    if(!all.TryGetValue(m.Name,out list))all[m.Name]=list=new List<Material>();
                    list.Add(m);
                }
            }
        }
        return all;
    }
    static string MapOf(string stage) {
        var ts=Tokens(stage);
        int k=Array.IndexOf(ts,"map");
        Require(k>=0 && k+1<ts.Length,"Reference stage has no map directive");
        return ts[k+1];
    }
    static string Scroll(string stage,string x,string y) {
        var r=new Regex(@"(?im)^([ \t]*tcmod[ \t]+scroll[ \t]+)[-+.0-9]+[ \t]+[-+.0-9]+(?=[ \t\r]*$)");
        Require(r.Matches(stage).Count==1,"Reference animation is not a single supported scroll");
        return r.Replace(stage, match => match.Groups[1].Value + x + " " + y);
    }
    static string Scale(string stage,string x,string y) {
        var r=new Regex(@"(?im)^([ \t]*tcmod[ \t]+scale[ \t]+)[-+.0-9]+[ \t]+[-+.0-9]+(?=[ \t\r]*$)");
        Require(r.Matches(stage).Count==1,"Reference animation has unsupported scale");
        return r.Replace(stage, match => match.Groups[1].Value + x + " " + y);
    }
    // Fail closed on an unknown stage token, just as Rend2 ParseStage does.
    // This checks the exact generated token stream, not just the stage count.
    static void ValidateStage(string stage, bool lightmap, string name) {
        var ts=Tokens(stage);
        Require(ts.Length>=2 && ts[0]=="{" && ts[ts.Length-1]=="}","Invalid stage braces: "+name);
        int i=1, maps=0, scales=0, scrolls=0, transforms=0, blends=0, rgbs=0, fogs=0;
        while(i<ts.Length-1) {
            string op=ts[i++];
            if(op=="map") {
                Require(i<ts.Length-1 && (lightmap?ts[i]=="$lightmap":ts[i].StartsWith(Prefix+"pool3d_")),"Invalid map: "+name);
                i++; maps++;
            } else if(op=="blendfunc") {
                Require(i+1<ts.Length-1 && ts[i]=="gl_dst_color" && ts[i+1]==(lightmap?"gl_zero":"gl_one"),"Invalid blend: "+name);
                i+=2; blends++;
            } else if(op=="rgbgen") {
                Require(i<ts.Length-1 && ts[i]=="identity","Invalid rgbgen: "+name);
                i++; rgbs++;
            } else if(op=="fog") {
                Require(!lightmap && i<ts.Length-1 && ts[i]=="on","Invalid fog: "+name);
                i++; fogs++;
            } else if(op=="tcmod") {
                Require(!lightmap && i<ts.Length-1,"Invalid tcmod: "+name);
                string mode=ts[i++];
                int count;
                if(mode=="scale"){count=2; scales++;}
                else if(mode=="scroll"){count=2; scrolls++;}
                else if(mode=="transform"){count=6; transforms++;}
                else throw new InvalidDataException("Unknown tcmod "+mode+" in "+name);
                Require(i+count<=ts.Length-1,"Missing tcmod operands: "+name);
                for(int n=0;n<count;n++){
                    double v;
                    Require(Double.TryParse(ts[i++],System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out v) && !Double.IsNaN(v) && !Double.IsInfinity(v),"Invalid tcmod number: "+name);
                }
            } else throw new InvalidDataException("Unknown stage directive "+op+" in "+name);
        }
        Require(i==ts.Length-1 && maps==1 && blends==1 && rgbs==1 && fogs<=1 && transforms<=1,"Invalid stage directive count: "+name);
        Require(lightmap?(scales==0&&scrolls==0&&transforms==0):(scales==1&&scrolls==1),"Missing tcmod scale/scroll: "+name);
    }
    static bool Contains(string text,string sequence) {return (" "+Canon(text)+" ").Contains(" "+sequence+" ");}
    static string Make(Material m,Material reference,HashSet<string> images) {
        Require(m.Stages.Count>0 && m.Header!=null,"No stages: "+m.Name);
        Require(Contains(m.Header,"surfaceparm water")&&Contains(m.Header,"surfaceparm trans")&&Contains(m.Header,"surfaceparm nonsolid"),"Water contents directives differ: "+m.Name);
        Require(!Contains(m.Header,"deformvertexes")&&!Contains(m.Header,"sort")&&!Contains(m.Header,"portal"),"Unsupported custom top-level water directives: "+m.Name);
        // Require the tested composition family. Never invent textures or use
        // private textures in the release. Reference stages are taken from this installation.
        var r=reference.Stages;
        Require(r.Count==4,"water_calm2 must have exactly four known stages");
        string[] expected={Prefix+"pool3d_5c.tga",Prefix+"pool3d_6c.tga",Prefix+"pool3d_3c.tga","$lightmap"};
        for(int i=0;i<4;i++){
            Require(MapOf(r[i])==expected[i],"Unexpected water_calm2 texture at stage "+i);
            Require(Contains(r[i],i==3?"blendfunc gl_dst_color gl_zero":"blendfunc gl_dst_color gl_one"),"Unexpected water_calm2 blend at stage "+i);
            if(i<3){
                string stem=expected[i].Substring(0,expected[i].Length-4);
                Require(images.Contains(expected[i])||images.Contains(stem+".jpg")||images.Contains(stem+".png")||images.Contains(stem+".dds"),"Missing water reference image "+expected[i]);
            }
        }
        var stages=new List<string>();
        if(m.Name==Targets[0]){
            // Exact reference ripple composition, with slower movement for the lake.
            // Forest UVs repeat per 512 world units vs 128 in Factory: scale x4.
            Require(m.Stages.Count==4,"Unexpected lake stage count");
            stages.Add(Scale(Scroll(r[0],"-.018",".001"),"2","2"));
            stages.Add(Scale(Scroll(r[1],".009","-.001"),"2","2"));
            stages.Add(Scale(Scroll(r[2],".001",".009"),"1","2"));
        }else if(m.Name==Targets[1]){
            Require(m.Stages.Count==3,"Unexpected river stage count");
            // Two animated ripple layers in the authored +s/-t flow direction.
            // Preserve the original number of authored stages.
            stages.Add(Scale(Scroll(r[0],".035","-.012"),"2","2"));
            stages.Add(Scale(Scroll(r[1],".0175","-.006"),"2","2"));
        }else{
            Require(m.Stages.Count==2,"Unexpected Dam stage count");
            // One ripple stage plus original lightmap: no additional authored pass.
            // BSP top plane has 256 world units per S repeat and 2560 per T repeat.
            // Reference uses 128 units per repeat, so compensate x2/x20 before
            // applying the 0.65 reference-scale variant. This also preserves
            // continuous coordinates down the adjacent sloped/vertical faces.
            string stage=Scale(Scroll(r[0],".001","-.025"),"1.3","13");
            // Dam originally lacks explicit fog-on stages; retain its local fog policy.
            if(!m.Stages.Any(x=>Contains(x,"fog on")))stage=Regex.Replace(stage,@"(?im)^[ \t]*fog[ \t]+on[ \t]*\r?\n","");
            stages.Add(stage);
        }
        stages.Add(r[3]);
        Require(stages.Count==m.Stages.Count,"Authored pass count changed: "+m.Name);
        string replacement=String.Join("\n\t",stages.ToArray());
        // Replace only complete stage span, keep original surface/fog directives
        // and all non-target definitions exactly byte-for-byte.
        return m.Text.Substring(0,m.FirstStage-m.Start)+replacement+m.Text.Substring(m.LastStage-m.Start);
    }
    public static void Run(string baseMain,string homeMain,bool remove){
        Directory.CreateDirectory(homeMain);
        string output=Path.Combine(homeMain,Overlay);
        if(File.Exists(output)){
            using(var z=ZipFile.OpenRead(output)){
                Require(z.GetEntry(Marker)!=null,"Existing overlay is not owned by this installer; refusing to overwrite.");
            }
            if(remove){File.Delete(output);Console.WriteLine("Water V1 removed; original packs untouched.");return;}
        }else if(remove){Console.WriteLine("No Water V1 overlay installed.");return;}
        Require(Directory.Exists(baseMain),"Main folder not found");
        Require(Directory.GetFiles(baseMain,"*").Any(x=>Path.GetFileName(x).Equals("pak0.pk3",StringComparison.OrdinalIgnoreCase)),"Original pak0.pk3 not found in Main");
        foreach(string root in new[]{baseMain,homeMain}.Distinct(StringComparer.OrdinalIgnoreCase)){
            Require(!Directory.GetFiles(root,"*").Any(p=>p.EndsWith(".pk3.pending",StringComparison.OrdinalIgnoreCase)),"Pending texture pack; launch/exit protected base first");
        }
        // Never silently stack a renamed V1 overlay (for example the user's
        // zzzzzzz_darkwolf_water_v1.pk3) with the canonical overlay.
        foreach(string root in new[]{baseMain,homeMain}.Distinct(StringComparer.OrdinalIgnoreCase))
            foreach(string p in Directory.GetFiles(root,"*").Where(x=>x.EndsWith(".pk3",StringComparison.OrdinalIgnoreCase))){
                if(String.Equals(Path.GetFullPath(p),Path.GetFullPath(output),StringComparison.OrdinalIgnoreCase))continue;
                using(var z=ZipFile.OpenRead(p))
                    Require(z.GetEntry(Marker)==null,"Old Water V1 overlay detected: "+p+". Remove or move it out of Main before installing V1.1.");
            }
        foreach(string p in Directory.GetFiles(homeMain,"*").Where(x=>x.EndsWith(".pk3",StringComparison.OrdinalIgnoreCase)&&!Path.GetFileName(x).StartsWith("mp_",StringComparison.OrdinalIgnoreCase)))
            Require(StringComparer.Ordinal.Compare(Key(Path.GetFileName(p)),Key(Overlay))<=0,"Higher priority home pak detected: "+Path.GetFileName(p));
        HashSet<string> images;
        var files=Scan(new[]{baseMain,homeMain},out images);
        var materials=Effective(files);
        foreach(string n in Targets.Concat(new[]{Reference}))Require(materials.ContainsKey(n),"Missing active water material: "+n);
        var refs=materials[Reference];
        Require(refs.Select(m=>Canon(m.Text)).Distinct().Count()==1,"Conflicting active water_calm2 definitions; no safe reference");
        Material reference=refs[0];
        var replacements=new Dictionary<string,List<Tuple<Material,string>>>(StringComparer.OrdinalIgnoreCase);
        foreach(string n in Targets){
            var defs=materials[n];
            Require(defs.Select(m=>Canon(m.Text)).Distinct().Count()==1,"Conflicting active definitions: "+n);
            foreach(var m in defs){
                List<Tuple<Material,string>> list;
                if(!replacements.TryGetValue(m.File,out list))replacements[m.File]=list=new List<Tuple<Material,string>>();
                list.Add(Tuple.Create(m,Make(m,reference,images)));
                Console.WriteLine("WATER_V1 "+m.Name+" source="+m.File+" stages="+m.Stages.Count+" sha="+Hash(Latin.GetBytes(m.Text)));
            }
        }
        var overrides=new Dictionary<string,byte[]>(StringComparer.OrdinalIgnoreCase);
        foreach(var pair in replacements){
            string path=pair.Key, before=Latin.GetString(files[path]), after=before;
            foreach(var item in pair.Value.OrderByDescending(x=>x.Item1.Start)){
                var m=item.Item1;after=after.Substring(0,m.Start)+item.Item2+after.Substring(m.End);
            }
            // Compare all non-target material definitions exactly (including reference).
            var a=Parse(before,path).Where(m=>!Targets.Contains(m.Name)).Select(m=>m.Text).ToArray();
            var b=Parse(after,path).Where(m=>!Targets.Contains(m.Name)).Select(m=>m.Text).ToArray();
            Require(a.SequenceEqual(b),"Non-target material changed: "+path);
            var old=Parse(before,path).Where(m=>Targets.Contains(m.Name)).ToArray();
            var newer=Parse(after,path).Where(m=>Targets.Contains(m.Name)).ToArray();
            Require(old.Length==newer.Length,"Target count changed");
            for(int i=0;i<old.Length;i++){
                Require(old[i].Name==newer[i].Name && old[i].Header==newer[i].Header && old[i].Stages.Count==newer[i].Stages.Count,"Water header/stage budget changed");
                Require(Canon(old[i].Text)!=Canon(newer[i].Text),"No visual change: "+old[i].Name);
                Require(MapOf(newer[i].Stages.Last())=="$lightmap","Lightmap not last");
            }
            string mtr=path.EndsWith(".mtr")?path:path.Substring(0,path.Length-7)+".mtr";
            Require(files.ContainsKey(mtr.Substring(0,mtr.Length-4)+".shader"),"Missing enumerated .shader twin: "+mtr);
            foreach(var material in newer)
                for(int stageIndex=0;stageIndex<material.Stages.Count;stageIndex++)
                    ValidateStage(material.Stages[stageIndex],stageIndex==material.Stages.Count-1,material.Name);
            overrides.Add(mtr,Latin.GetBytes(after));
        }
        Require(overrides.Count>0,"No override generated");
        // Regression reproducer: the actual corrupt directive lines from the
        // user's V1 PK3 must never pass the stage validator.
        bool rejected=false;
        try {ValidateStage("{ map textures/liquids/pool3d_5c.tga blendfunc GL_dst_color GL_one rgbgen identity 12 2 1-.018 .001 }",false,"V1_broken_fixture");}
        catch(InvalidDataException){rejected=true;}
        Require(rejected,"Regression: malformed V1 stage accepted");
        Console.WriteLine("PASS: strict generated stage syntax; malformed V1 regression fixture rejected.");
        // Only .mtr files, never .shader files; shader enumeration remains identical.
        // Verify installed effective definitions through the same material lookup.
        var simulated=new Dictionary<string,byte[]>(files,StringComparer.OrdinalIgnoreCase);
        foreach(var x in overrides)simulated[x.Key]=x.Value;
        var verified=Effective(simulated);
        foreach(string n in Targets.Concat(new[]{Reference})){
            Require(materials[n].Count==verified[n].Count,"Definition count changed "+n);
            if(n==Reference)Require(materials[n].Select(m=>m.Text).SequenceEqual(verified[n].Select(m=>m.Text)),"Reference modified");
            else Require(verified[n].All(m=>MapOf(m.Stages.Last())=="$lightmap" && m.Stages.Count==materials[n][0].Stages.Count),"Effective override not selected: "+n);
        }
        string tmp=output+".tmp";
        if(File.Exists(tmp))File.Delete(tmp);
        try{
            using(var z=ZipFile.Open(tmp,ZipArchiveMode.Create)){
                foreach(var x in overrides.OrderBy(x=>x.Key,StringComparer.Ordinal)){
                    using(var s=z.CreateEntry(x.Key,CompressionLevel.Optimal).Open())s.Write(x.Value,0,x.Value.Length);
                }
                using(var w=new StreamWriter(z.CreateEntry(Marker).Open(),new UTF8Encoding(false)))w.Write("DarkWolf Water V1; locally generated from installed assets; remove only this PK3.");
            }
            using(var z=ZipFile.OpenRead(tmp)){
                Require(z.Entries.Count==overrides.Count+1,"Invalid output archive");
                foreach(var x in overrides)Require(Bytes(z.GetEntry(x.Key)).SequenceEqual(x.Value),"ZIP roundtrip failed");
            }
            if(File.Exists(output))File.Replace(tmp,output,null);else File.Move(tmp,output);
        }finally{if(File.Exists(tmp))File.Delete(tmp);}
        Console.WriteLine("PASS: three materials; all original headers, reference and unrelated definitions preserved; authored stage budget 4/3/2.");
        Console.WriteLine("Generated "+output+" SHA256="+Hash(File.ReadAllBytes(output)));
    }
}
