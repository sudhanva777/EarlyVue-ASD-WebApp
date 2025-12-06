"""Generate PDF report for screening results."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


def generate_pdf_report(result_data: Dict[str, Any], output_path: Path) -> Path:
    """Generate a PDF report from screening result data."""
    if not HAS_REPORTLAB:
        # Fallback: create a simple text-based placeholder
        output_path.write_text(f"PDF Report\n\n{json.dumps(result_data, indent=2)}")
        return output_path
    
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=18
    )
    
    # Container for the 'Flowable' objects
    elements = []
    
    # Define styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#0066CC'),
        spaceAfter=30,
        alignment=1  # Center
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#333333'),
        spaceAfter=12,
        spaceBefore=20
    )
    
    # Title
    elements.append(Paragraph("EarlyVue ASD Screening Report", title_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Patient Information Section
    elements.append(Paragraph("Patient Information", heading_style))
    patient_info = [
        ['Name:', result_data.get('patient_name', 'N/A')],
        ['Patient ID:', result_data.get('patient_id', 'N/A')],
        ['Age:', str(result_data.get('patient_age', 'N/A'))],
        ['Gender:', result_data.get('patient_gender', 'N/A')],
        ['Screening Type:', result_data.get('screening_type', 'ASD Screening')],
        ['Date:', result_data.get('timestamp', datetime.now().isoformat())[:10]],
    ]
    
    patient_table = Table(patient_info, colWidths=[2*inch, 4*inch])
    patient_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f0f0')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
    ]))
    elements.append(patient_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Prediction Summary Section
    elements.append(Paragraph("Prediction Summary", heading_style))
    
    prediction = result_data.get('label', result_data.get('verdict', 'N/A'))
    probability = result_data.get('asd_probability', result_data.get('confidence', 0))
    confidence_level = result_data.get('confidence_level', 'Not provided')
    risk_level = result_data.get('risk_level', result_data.get('risk', 'Not provided'))
    
    summary_data = [
        ['Prediction:', prediction],
        ['Probability:', f"{probability:.6f}"],
        ['Confidence Level:', confidence_level],
        ['Risk Level:', risk_level],
        ['Explanation:', result_data.get('explanation', 'Not provided')],
    ]
    
    summary_table = Table(summary_data, colWidths=[2*inch, 4*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8f4f8')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Model Predictions Section
    model_probs = result_data.get('model_probs', {})
    if model_probs:
        elements.append(Paragraph("Model Predictions", heading_style))
        elements.append(Paragraph(
            "Individual base models: XGBoost, LightGBM, SVM, RandomForest | "
            "Ensembled: Logistic Regression + Calibration Classifier",
            styles['Normal']
        ))
        elements.append(Spacer(1, 0.1*inch))
        
        model_data = [['Model', 'ASD Probability', 'Percentage']]
        # Order: XGBoost, LightGBM, SVM, RandomForest, Ensembled
        model_order = ['XGBoost', 'LightGBM', 'SVM', 'RandomForest', 'Ensembled']
        for model in model_order:
            if model in model_probs:
                prob = model_probs[model]
                model_data.append([model, f"{prob:.6f}", f"{(prob * 100):.2f}%"])
        
        model_table = Table(model_data, colWidths=[2.5*inch, 2*inch, 1.5*inch])
        model_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0066CC')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            # Highlight Ensembled row
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e8f4f8')),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ]))
        elements.append(model_table)
        elements.append(Spacer(1, 0.3*inch))
    
    # Additional Information
    elements.append(Paragraph("Additional Information", heading_style))
    additional_info = [
        ['Verdict:', result_data.get('verdict', 'N/A')],
        ['Confidence Score:', f"{(result_data.get('confidence', 0) * 100):.2f}%"],
        ['Duration:', result_data.get('duration', 'N/A')],
    ]
    
    additional_table = Table(additional_info, colWidths=[2*inch, 4*inch])
    additional_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f9f9f9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
    ]))
    elements.append(additional_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Footer note
    elements.append(Spacer(1, 0.2*inch))
    note_style = ParagraphStyle(
        'Note',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.grey,
        alignment=1,  # Center
        fontStyle='italic'
    )
    elements.append(Paragraph(
        "Note: This is a screening tool. Final diagnosis requires clinical evaluation.",
        note_style
    ))
    
    # Build PDF
    doc.build(elements)
    return output_path

