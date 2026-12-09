import os
from datetime import datetime
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration

def generate_forensic_pdf(stored_data, output_path='forensic_report.pdf'):
    """
    Generate professional forensic report PDF with Chain of Custody.
    Structure:
    1. Cover page
    2. Chain of Custody
    3. Executive Summary
    4. MITRE ATT&CK Mapping
    5. Timeline Analysis
    6. Recommendations
    7. Raw AI Report
    """
    
    filename = stored_data.get('filename', 'Unknown')
    total_alerts = stored_data.get('total_alerts', 0)
    critical_count = stored_data.get('critical_count', 0)
    ai_report = stored_data.get('ai_report', 'No AI report available')
    coc_text = stored_data.get('coc', 'No Chain of Custody available')
    mitre_data = stored_data.get('mitre_data', [])
    timeline_data = stored_data.get('timeline_data', [])
    mitigations = stored_data.get('mitigations', [])
    
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Build MITRE table HTML
    mitre_table_html = ""
    if mitre_data:
        mitre_table_html = "<table class='mitre-table'><thead><tr><th>Tactic</th><th>Technique ID</th><th>Description</th></tr></thead><tbody>"
        for item in mitre_data:
            mitre_table_html += f"<tr><td>{item.get('Tactic', 'Unknown')}</td><td>{item.get('Technique ID', '')}</td><td>{item.get('Description', '')}</td></tr>"
        mitre_table_html += "</tbody></table>"
    
    # Build Timeline table HTML
    timeline_table_html = ""
    if timeline_data:
        timeline_table_html = "<table class='timeline-table'><thead><tr><th>Timestamp</th><th>Event/Action</th><th>Attacker Behavior</th></tr></thead><tbody>"
        for item in timeline_data:
            timeline_table_html += f"<tr><td>{item.get('Timestamp', '')}</td><td>{item.get('Event/Action', '')}</td><td>{item.get('Attacker Behavior / Context', '')}</td></tr>"
        timeline_table_html += "</tbody></table>"
    
    # Build Recommendations list
    recommendations_html = ""
    if mitigations:
        recommendations_html = "<ol class='recommendations'>"
        for rec in mitigations:
            recommendations_html += f"<li>{rec}</li>"
        recommendations_html += "</ol>"
    
    # HTML template
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Forensic Analysis Report</title>
    </head>
    <body>
        <!-- Cover Page -->
        <div class="cover-page">
            <h1>AI-Assisted Forensic Analysis Report</h1>
            <h2>SIEM Log Analysis</h2>
            <div class="cover-info">
                <p><strong>File:</strong> {filename}</p>
                <p><strong>Total Events:</strong> {total_alerts:,}</p>
                <p><strong>Critical Threats:</strong> {critical_count}</p>
                <p><strong>Generated:</strong> {timestamp}</p>
                <p><strong>Platform:</strong> ForensicAI - SOC Dashboard</p>
            </div>
        </div>
        
        <!-- Chain of Custody -->
        <div class="section">
            <h2>Chain of Custody</h2>
            <p class="section-intro">Hash-chained tamper-evident ledger (CustodyChainGuardian framework, IEEE 2024)</p>
            <pre class="code-block">{coc_text}</pre>
        </div>
        
        <!-- Executive Summary -->
        <div class="section">
            <h2>Executive Summary</h2>
            <p>This report presents the findings from an AI-assisted forensic analysis of {total_alerts:,} SIEM log events. The analysis identified {critical_count} critical threats and mapped adversary behavior to the MITRE ATT&CK framework.</p>
            <p>The investigation was conducted using the ForensicAI platform with automated threat detection, timeline reconstruction, and mitigation recommendations.</p>
        </div>
        
        <!-- MITRE ATT&CK -->
        <div class="section">
            <h2>MITRE ATT&CK Mapping</h2>
            <p class="section-intro">{len(mitre_data)} techniques identified</p>
            {mitre_table_html}
        </div>
        
        <!-- Timeline -->
        <div class="section">
            <h2>Timeline Analysis</h2>
            <p class="section-intro">{len(timeline_data)} events reconstructed with causal context</p>
            {timeline_table_html}
        </div>
        
        <!-- Recommendations -->
        <div class="section">
            <h2>Mitigation Recommendations</h2>
            <p class="section-intro">{len(mitigations)} actionable defensive strategies</p>
            {recommendations_html}
        </div>
        
        <!-- Raw AI Report -->
        <div class="section">
            <h2>Raw AI Forensic Report</h2>
            <p class="section-intro">Full unedited narrative from the LLM analysis</p>
            <div class="raw-report">{ai_report.replace(chr(10), '<br>')}</div>
        </div>
        
        <div class="footer">
            <p>Generated by ForensicAI - AI-Assisted Forensic Analysis System</p>
            <p>{timestamp}</p>
        </div>
    </body>
    </html>
    """
    
    # CSS styling
    css_content = """
    @page {
        size: A4;
        margin: 2cm;
    }
    
    body {
        font-family: 'Helvetica', 'Arial', sans-serif;
        font-size: 11pt;
        line-height: 1.6;
        color: #333;
    }
    
    .cover-page {
        text-align: center;
        padding: 100px 0;
        page-break-after: always;
    }
    
    .cover-page h1 {
        font-size: 28pt;
        color: #0077b6;
        margin-bottom: 10px;
    }
    
    .cover-page h2 {
        font-size: 18pt;
        color: #666;
        margin-top: 0;
    }
    
    .cover-info {
        margin-top: 60px;
        text-align: left;
        max-width: 400px;
        margin-left: auto;
        margin-right: auto;
    }
    
    .cover-info p {
        margin: 8px 0;
        font-size: 12pt;
    }
    
    .section {
        page-break-after: always;
        margin-bottom: 30px;
    }
    
    .section:last-child {
        page-break-after: auto;
    }
    
    h2 {
        color: #0077b6;
        border-bottom: 2px solid #0077b6;
        padding-bottom: 8px;
        margin-top: 30px;
        font-size: 18pt;
    }
    
    .section-intro {
        color: #666;
        font-style: italic;
        margin-bottom: 20px;
    }
    
    .code-block {
        background: #f5f5f5;
        border: 1px solid #ddd;
        padding: 15px;
        font-family: 'Courier New', monospace;
        font-size: 9pt;
        white-space: pre-wrap;
        word-wrap: break-word;
    }
    
    table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 15px;
        font-size: 10pt;
    }
    
    thead {
        background: #0077b6;
        color: white;
    }
    
    th, td {
        padding: 10px;
        text-align: left;
        border: 1px solid #ddd;
    }
    
    tbody tr:nth-child(even) {
        background: #f9f9f9;
    }
    
    .recommendations {
        margin-top: 15px;
    }
    
    .recommendations li {
        margin-bottom: 12px;
        line-height: 1.5;
    }
    
    .raw-report {
        background: #f9f9f9;
        border: 1px solid #ddd;
        padding: 20px;
        font-size: 10pt;
        line-height: 1.6;
    }
    
    .footer {
        text-align: center;
        margin-top: 50px;
        padding-top: 20px;
        border-top: 1px solid #ddd;
        color: #999;
        font-size: 9pt;
    }
    """
    
    # Generate PDF
    font_config = FontConfiguration()
    HTML(string=html_content).write_pdf(
        output_path,
        stylesheets=[CSS(string=css_content, font_config=font_config)],
        font_config=font_config
    )
    
    print(f"[PDF] Generated forensic report: {output_path}", flush=True)
    return output_path