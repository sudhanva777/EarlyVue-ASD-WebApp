import React from 'react';
import { useNavigate } from 'react-router-dom';

const ScreeningHistory = ({ screenings }) => {
  const navigate = useNavigate();

  const getRiskClass = (risk) => {
    switch (risk) {
      case 'high': return 'risk-high';
      case 'medium': return 'risk-medium';
      case 'low': return 'risk-low';
      default: return '';
    }
  };

  const getRiskText = (risk) => {
    switch (risk) {
      case 'high': return 'High Risk';
      case 'medium': return 'Medium Risk';
      case 'low': return 'Low Risk';
      default: return 'Unknown';
    }
  };

  const formatDate = (dateString) => {
    try {
      return new Date(dateString).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric'
      });
    } catch (error) {
      return 'Invalid Date';
    }
  };

  // Handle case when screenings is not provided or is empty
  if (!screenings || screenings.length === 0) {
    return (
      <div className="screening-history">
        <h2>Recent Screenings</h2>
        <div className="screening-list empty">
          <div className="empty-state">
            <div className="empty-icon">📋</div>
            <h3>No Screenings Yet</h3>
            <p>Start your first screening to see results here</p>
            <button
              className="btn btn-primary"
              onClick={() => navigate('/screening')}
            >
              Start Screening
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="screening-history">
      <h2>Recent Screenings</h2>
      <div className="screening-list">
        {screenings.map((screening) => (
          <div key={screening.id || Math.random()} className="screening-item">
            <div className="screening-date">
              <span className="date">{formatDate(screening.date)}</span>
              <span className="duration">{screening.duration || 'N/A'}</span>
            </div>
            <div className="screening-result">
              <span className={`risk-badge ${getRiskClass(screening.risk)}`}>
                {getRiskText(screening.risk)}
              </span>
              <span className="score">Score: {screening.score || 0}/100</span>
            </div>
            <div className="screening-actions">
              {screening.verdict && (
                <span className="verdict-text" style={{ fontSize: '0.9rem', color: '#2E7D32', fontWeight: '600' }}>
                  {screening.verdict}
                </span>
              )}
              <button
                className="btn btn-sm btn-primary"
                onClick={async () => {
                  try {
                    // Prepare data for PDF generation
                    const pdfData = {
                      patient_name: screening.childName || screening.patient_name,
                      patient_id: screening.childId || screening.patient_id,
                      patient_age: screening.patientAge || screening.patient_age || '',
                      patient_gender: screening.patientGender || screening.patient_gender || '',
                      screening_type: screening.type || 'ASD Screening',
                      verdict: screening.verdict,
                      label: screening.label || (screening.verdict === 'Autistic Syndrome' ? 'ASD' : 'NON-ASD'),
                      confidence: screening.confidence,
                      asd_probability: screening.asdProbability || screening.confidence,
                      confidence_level: screening.confidenceLevel || 'Not provided',
                      risk_level: screening.riskLevel || screening.risk,
                      explanation: screening.explanation || 'Not provided',
                      model_probs: screening.modelProbs || {},
                      duration: screening.duration,
                      timestamp: screening.timestamp
                    };

                    const response = await fetch('http://localhost:5000/api/generate_pdf', {
                      method: 'POST',
                      headers: {
                        'Content-Type': 'application/json',
                      },
                      body: JSON.stringify(pdfData)
                    });

                    const data = await response.json();
                    if (data.success) {
                      const downloadUrl = `http://localhost:5000/api/download_report/${data.filename}`;
                      window.open(downloadUrl, '_blank');
                    } else {
                      alert(`Failed to generate PDF: ${data.error}`);
                    }
                  } catch (error) {
                    console.error('Error generating PDF:', error);
                    alert('Failed to generate PDF. Please try again.');
                  }
                }}
              >
                📄 Download PDF
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export default ScreeningHistory;