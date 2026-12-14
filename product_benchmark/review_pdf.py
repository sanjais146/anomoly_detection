"""Render the academic review from the final report. Optional dependency: reportlab."""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak

OUT = Path(__file__).resolve().parents[1]/"reports/product_phase1"


def render():
    report = json.loads((OUT/"coordination-validation.json").read_text())
    ink = colors.HexColor("#193536")
    green = colors.HexColor("#12584d")
    body = ParagraphStyle("body",fontName="Helvetica",fontSize=11,leading=16,textColor=ink,spaceAfter=9)
    sub = ParagraphStyle("sub",parent=body,fontName="Helvetica-Bold",fontSize=15,leading=19,
                         textColor=green,spaceBefore=8,spaceAfter=7)
    title = ParagraphStyle("title",parent=sub,fontSize=24,leading=29)
    story = []
    def p(text,style=body):
        story.append(Paragraph(text,style))
    def table(headers,rows,widths):
        obj = Table([headers]+rows,colWidths=widths,hAlign="LEFT",repeatRows=1)
        obj.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),green),("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),9.5),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor("#eaf2ee"),colors.white]),
            ("ALIGN",(1,0),(-1,-1),"RIGHT"),("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7)]))
        story.extend([obj,Spacer(1,14)])
    def frame(canvas,doc):
        canvas.setFillColor(green)
        canvas.rect(0,A4[1]-9,A4[0],9,fill=True,stroke=False)
        canvas.setFont("Helvetica-Bold",9)
        canvas.drawString(46,A4[1]-37,"E-COMMERCE ANOMALY DETECTION   /   PRODUCT BENCHMARK   /   PHASE 1")
        canvas.setFont("Helvetica",9)
        canvas.drawString(46,29,"Academic project review   |   Validation cohort")
        canvas.drawRightString(A4[0]-46,29,str(doc.page))
    p("Can review histories identify a product recruitment campaign?",title)
    p("One decision per product at an assigned date. A positive outcome requires a documented first recruitment post in the preceding 28 days, including the decision date.")
    p("Results at calibration-locked thresholds",sub)
    chosen = [("boosted","Original tree","balanced_f1"),("history_boosted","History tree","balanced_f1"),
              ("additive_graph","Additive coordination","balanced_f1"),("expanded_graph","Coordination trees","balanced_f1"),
              ("history_boosted","History tree, recall rule","high_recall"),("hard_graph","Hard backgrounds, recall rule","high_recall")]
    rows = []
    for key,label,policy in chosen:
        m=report["methods"][key][policy]["validation"]
        rows.append([label,m["tp"],m["fp"],f"{m['precision']:.1%}",f"{m['recall']:.1%}",f"{m['f1']:.1%}"])
    table(["Model and operating point","Hits","Unmatched","Precision","Recall","F1"],rows,[171,44,78,73,55,55])
    p("The strongest observed F1 was 33.33%. Its 36 investigations found 13 of 42 recorded events. For high coverage, the history tree found 37 events in 240 flags. No operating point achieved 80% precision, recall and F1 together.")
    p("What the comparison establishes",sub)
    p("The original activity tree and the new models see the same 452 validation products. Compared with the original tree, the additive model's F1 gain was 7.79 percentage points. Its descriptive paired 95% interval ranged from -4.81 to +20.37 points. Both validation dates have already been used for development.")
    p("Frozen Electronics TGAT transfer scored 15.43% F1. The published GNN-EADD study used different ground truth and seller relations. Its results cannot serve as a direct numerical comparison.")
    story.append(PageBreak())
    p("Evidence available at decision time",title)
    p("The public Amazon release records observed recruitment posts. Its product flag derives from a prior classifier. The benchmark uses the dated posts for its positive label. A product without a matching record has unresolved underlying status.")
    p("Cohort and training support",sub)
    rows=[]
    for key,label in [("train","Training, one window"),("expanded","Training, repeated windows"),
                      ("calibrate","Calibration"),("validation","Validation")]:
        v=report["support"][key]
        rows.append([label,v["products"],v["rows"],v["positive_products"]])
    table(["Stage","Products","Windows","Positive products"],rows,[190,80,83,123])
    p("A fixed hash assigns a cutoff before checking outcomes. Training, calibration, validation and reserved products are disjoint. An additional 445 products are reserved for final evaluation. Repeated training windows are downweighted by their number per product.")
    p("Model inputs and controls",sub)
    p("Activity counts and ratings cover the past 28 days, with 84 additional days for context. Reviewer overlap is measured against training products only. Each product excludes its own links. Matched CatBoost controls separate the effects of more training examples, coordination measurements and weighting difficult background examples.")
    p("An additive spline model tests whether nonlinear feature effects suffice. Appending observed lifetime measurements reduced average precision from 25.73% to 23.44% for that control. Review history can be incomplete, and the archive's first review need not be the listing's creation date.")
    p("False-alarm audit",sub)
    p("Of the original tree's 197 unmatched flags, 53 products had an earlier record, 62 had a later record and 82 had none. The later dates enter retrospective evaluation only. Twenty-two positive calibration products limit the stability of the operating threshold.")
    story.append(PageBreak())
    p("Equal workload and live demonstration",title)
    rows=[]
    for key,label in [("frozen_tgat","Frozen TGAT transfer"),("boosted","Original activity tree"),("history_boosted","History tree"),
                      ("expanded_activity","Expanded activity"),("expanded_graph","Expanded coordination"),
                      ("hard_graph","Hard-background coordination"),("additive_graph","Additive coordination")]:
        method=report["methods"][key]
        rows.append([label,method["at_capacity"]["27"],method["at_capacity"]["232"],
                     f"{method['balanced_f1']['validation']['average_precision']:.2%}"])
    table(["Ranking","Hits / 27 slots","Hits / 232 slots","Average precision"],rows,[174,91,98,113])
    p("Budgets are divided proportionally across two validation dates. At 27 slots the hard-background policy found four additional records over the original tree. At 232 slots it found two fewer. Its high-recall threshold produced 337 unmatched alerts and failed the precision promotion rule.")
    p("Demonstrate the benchmark",sub)
    p("Open coordination-review.html for the offline review. Switch the calibration rule, compare fixed capacities, select a product, and reveal its outcome. Use start-product-phase1.cmd for live inference at http://127.0.0.1:8011/product-benchmark.")
    p("Run the packaged case to reconstruct B0000631ZM's April 17 decision from dated reviews. The endpoint computes new features and runs the saved models. A JSON upload supports the same workflow on caller-supplied history.")
    p("Reproducibility and next decision",sub)
    p("The branch stores the manifest, calibration thresholds, model checkpoints, predictions and training commands. Independent CPU runs produced identical validation JSON, offline review and example input. Keep the final test products reserved. Next, seek more independently documented cases and evaluate a product-trained temporal model under separate approval.")
    dest=OUT/"Phase-1-Product-Review.pdf"
    SimpleDocTemplate(str(dest),pagesize=A4,leftMargin=46,rightMargin=46,topMargin=56,bottomMargin=48,
                      title="Phase 1: Product recruitment detection").build(story,onFirstPage=frame,onLaterPages=frame)


if __name__=="__main__":
    render()
