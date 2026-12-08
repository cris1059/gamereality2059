using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Xml.Linq;

// Rasterize the internal cartographic drawing without relying on a web browser.
public class RasterizePlan
{
    static readonly CultureInfo CI=CultureInfo.InvariantCulture;
    static readonly Regex Numbers=new Regex(@"[-+]?(?:\d+\.?\d*|\.\d+)",RegexOptions.Compiled);
    static readonly StringFormat Form=(StringFormat)StringFormat.GenericTypographic.Clone();
    static string A(XElement e,string name,string fallback="") { return (string)e.Attribute(name)??fallback; }
    static float F(XElement e,string name,float fallback=0) {
        string v=A(e,name);return v==""?fallback:float.Parse(v,CI);
    }
    static float[] Nums(string s) { return Numbers.Matches(s).Cast<Match>().Select(m=>float.Parse(m.Value,CI)).ToArray(); }
    static Color ColorOf(XElement e,string attr) {
        string c=A(e,attr,"none");if(c=="none")return Color.Transparent;
        Color rgb=ColorTranslator.FromHtml(c);
        return Color.FromArgb((int)Math.Round(255*F(e,"opacity",1)),rgb);
    }
    static Pen Stroke(XElement e) {
        var pen=new Pen(ColorOf(e,"stroke"),F(e,"stroke-width",1));
        pen.LineJoin=LineJoin.Round;
        if(A(e,"stroke-linecap")=="round"){pen.StartCap=LineCap.Round;pen.EndCap=LineCap.Round;}
        if(e.Attribute("stroke-dasharray")!=null)
            pen.DashPattern=Nums(A(e,"stroke-dasharray")).Select(v=>v/pen.Width).ToArray();
        return pen;
    }
    static void PaintPath(Graphics g,XElement e,GraphicsPath p,bool text=false) {
        Color cl=ColorOf(e,"fill");Color st=ColorOf(e,"stroke");
        if(text && st.A>0)using(var pen=Stroke(e))g.DrawPath(pen,p);
        if(cl.A>0)using(var brush=new SolidBrush(cl))g.FillPath(brush,p);
        if(!text && st.A>0)using(var pen=Stroke(e))g.DrawPath(pen,p);
    }
    static void Type(Graphics g,XElement e) {
        string text=e.Value,name=A(e,"font-family","Segoe UI").Split(',')[0];
        using(var family=new FontFamily(name)) {
            FontStyle style=F(e,"font-weight",400)>=600 && family.IsStyleAvailable(FontStyle.Bold)?FontStyle.Bold:FontStyle.Regular;
            float size=F(e,"font-size"),spacing=F(e,"letter-spacing"),x=F(e,"x"),y=F(e,"y");
            float ascent=(float)family.GetCellAscent(style)/family.GetEmHeight(style)*size;
            using(var font=new Font(family,size,style,GraphicsUnit.Pixel))
            using(var p=new GraphicsPath()) {
                p.FillMode=FillMode.Winding;
                float total=spacing==0?g.MeasureString(text,font,PointF.Empty,Form).Width:0;
                List<float> advances=new List<float>();
                if(spacing!=0) {
                    foreach(char c in text){ float w=g.MeasureString(c.ToString(),font,PointF.Empty,Form).Width+spacing;advances.Add(w);total+=w; }
                    total-=spacing;
                }
                string anchor=A(e,"text-anchor");
                if(anchor=="end")x-=total;
                if(anchor=="middle")x-=total/2;
                if(spacing==0) p.AddString(text,family,(int)style,size,new PointF(x,y-ascent),Form);
                else {
                    for(int i=0;i<text.Length;i++){
                        p.AddString(text[i].ToString(),family,(int)style,size,new PointF(x,y-ascent),Form);x+=advances[i];
                    }
                }
                PaintPath(g,e,p,true);
            }
        }
    }
    static void Draw(Graphics g,XElement e) {
        string tag=e.Name.LocalName;
        if(tag=="defs")return;
        if(tag=="svg" || tag=="g") {
            GraphicsState state=g.Save();
            if(e.Attribute("clip-path")!=null)g.SetClip(new RectangleF(66,156,1264,948));
            foreach(var child in e.Elements()) Draw(g,child);
            g.Restore(state);return;
        }
        if(tag=="image") {
            string url=A(e,"href");byte[] bytes=Convert.FromBase64String(url.Substring(url.IndexOf(',')+1));
            using(var s=new MemoryStream(bytes))using(var im=Image.FromStream(s))
                g.DrawImage(im,new RectangleF(F(e,"x"),F(e,"y"),F(e,"width"),F(e,"height")));
            return;
        }
        if(tag=="text"){Type(g,e);return;}
        using(var p=new GraphicsPath()) {
            if(tag=="rect")p.AddRectangle(new RectangleF(F(e,"x"),F(e,"y"),F(e,"width"),F(e,"height")));
            else if(tag=="line")p.AddLine(F(e,"x1"),F(e,"y1"),F(e,"x2"),F(e,"y2"));
            else if(tag=="circle"){
                float r=F(e,"r");p.AddEllipse(F(e,"cx")-r,F(e,"cy")-r,r*2,r*2);
            } else if(tag=="polygon" || tag=="polyline") {
                float[] v=Nums(A(e,"points"));
                PointF[] pts=Enumerable.Range(0,v.Length/2).Select(i=>new PointF(v[2*i],v[2*i+1])).ToArray();
                if(tag=="polygon")p.AddPolygon(pts);else p.AddLines(pts);
            } else if(tag=="path") {
                string d=A(e,"d");float[] v=Nums(d);
                if(d.Contains(" l ")){
                    List<PointF> pts=new List<PointF>();float xx=v[0],yy=v[1];pts.Add(new PointF(xx,yy));
                    for(int k=2;k<v.Length;k+=2){xx+=v[k];yy+=v[k+1];pts.Add(new PointF(xx,yy));}
                    p.AddPolygon(pts.ToArray());
                }else{
                    for(int k=0;k+3<v.Length;k+=4){p.StartFigure();p.AddLine(v[k],v[k+1],v[k+2],v[k+3]);}
                }
            } else throw new InvalidDataException("Unsupported element "+tag);
            PaintPath(g,e,p);
        }
    }
    public static void Main(string[] args) {
        Form.FormatFlags|=StringFormatFlags.MeasureTrailingSpaces;
        XElement svg=XDocument.Load(args[0]).Root;float scale=(args.Length>2)?float.Parse(args[2],CI):1.5f;
        int w=(int)Math.Round(F(svg,"width")*scale),h=(int)Math.Round(F(svg,"height")*scale);
        using(var b=new Bitmap(w,h,PixelFormat.Format32bppArgb))using(var g=Graphics.FromImage(b)) {
            g.PageUnit=GraphicsUnit.Pixel;g.ScaleTransform(scale,scale);g.SmoothingMode=SmoothingMode.AntiAlias;
            g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit;g.InterpolationMode=InterpolationMode.HighQualityBicubic;
            g.PixelOffsetMode=PixelOffsetMode.HighQuality;Draw(g,svg);b.Save(args[1],ImageFormat.Png);
        }
        Console.WriteLine("PLANTA {0} x {1}",w,h);
    }
}
