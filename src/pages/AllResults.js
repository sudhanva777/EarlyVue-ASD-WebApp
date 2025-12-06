import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import Header from '../components/ParentDashboard/Header';
import { useAuth } from '../services/auth';
import { getPatientsByUserId } from '../services/database';
import '../styles/results.css';
import '../styles/medical-theme.css';

const AllResults = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [selectedChild, setSelectedChild] = useState('all');
  const [filterPeriod, setFilterPeriod] = useState('all');
  const [children, setChildren] = useState([]);
  const [loadingChildren, setLoadingChildren] = useState(true);

  // Start with empty results - will be populated after screenings
  // Load results from localStorage on mount - user-specific
  const [allResults, setAllResults] = useState([]);

  // Function to add new screening result - memoized to prevent infinite loops
  const addScreeningResult = useCallback((newResult) => {
    if (!user) return;
    
    // Prefer the raw backend JSON prediction data (from Python) to drive
    // label, verdict and probabilities so the UI exactly matches the
    // backend model output.
    const backendPrediction = newResult.prediction_data || {};

    const decisionThreshold =
      newResult.asd_decision_threshold ??
      backendPrediction.asd_decision_threshold ??
      null;

    const asdProbability =
      backendPrediction.asd_probability ??
      newResult.asd_probability ??
      newResult.asdProbability ??
      newResult.confidence ??
      0;

    const backendLabel =
      backendPrediction.label ||
      newResult.label ||
      (newResult.verdict === 'Autistic Syndrome' ? 'ASD' : 'Non-ASD');

    // Derive verdict text strictly from backend label where possible
    const verdict =
      newResult.verdict ||
      (backendLabel === 'ASD' ? 'Autistic Syndrome' : 'Not Autistic');

    // Risk bucket derived from backend risk_level if available, otherwise from verdict/probability
    const backendRiskLevel = backendPrediction.risk_level || newResult.risk_level || '';
    const risk =
      backendRiskLevel.toLowerCase().includes('high') || backendLabel === 'ASD'
        ? 'high'
        : backendRiskLevel.toLowerCase().includes('borderline')
          ? 'medium'
          : (asdProbability >= 0.5 ? 'medium' : 'low');
    
    // Calculate score from confidence (0-1 to 0-100)
    const score = asdProbability ? Math.round(asdProbability * 100) : 0;
    
    const newResultData = {
      id: Date.now(),
      userId: user.id,
      childId: newResult.patient_id,
      childName: newResult.patient_name,
      patientAge: newResult.patient_age || newResult.age || '',
      patientGender: newResult.patient_gender || newResult.gender || '',
      date: newResult.timestamp ? new Date(newResult.timestamp).toISOString().split('T')[0] : new Date().toISOString().split('T')[0],
      type: newResult.screening_type || 'ASD Screening',
      risk: risk,
      score: score,
      duration: newResult.duration ? `${Math.round(newResult.duration / 60 * 10) / 10} minutes` : 'N/A',
      verdict: verdict,
      label: backendLabel || (verdict === 'Autistic Syndrome' ? 'ASD' : 'NON-ASD'),
      confidence: asdProbability || 0,
      asdProbability: asdProbability,
      confidenceLevel: newResult.confidence_level || 
        (asdProbability >= 0.8 || asdProbability <= 0.2 ? 'High' : 
         asdProbability >= 0.6 || asdProbability <= 0.4 ? 'Medium' : 'Low'),
      riskLevel: backendRiskLevel || risk,
      explanation: newResult.explanation || 'Not provided',
      modelProbs: newResult.model_probs || {},
      featureImportance: newResult.feature_importance || {},
      pdfReportFilename: newResult.pdf_report_filename || '',
      pdfReportUrl: newResult.pdfReportUrl || '',
      trackerLogs: newResult.trackerLogs || '',
      trackerErrors: newResult.trackerErrors || '',
      trackerStdout: newResult.tracker?.stdout || '',
      trackerStderr: newResult.tracker?.stderr || '',
      timestamp: newResult.timestamp || new Date().toISOString(),
      predictionData: newResult.prediction_data || {},
      asdDecisionThreshold: decisionThreshold
    };
    
    setAllResults(prev => {
      const updated = [...prev, newResultData];
      // Save to user-specific localStorage
      const storageKey = `screeningResults_${user.id}`;
      localStorage.setItem(storageKey, JSON.stringify(updated));
      window.dispatchEvent(new CustomEvent('screeningResultsUpdated', {
        detail: {
          userId: user.id,
          childId: newResultData.childId
        }
      }));
      return updated;
    });
  }, [user]);

  // Fetch registered children and load user-specific screening results
  useEffect(() => {
    const fetchChildren = async () => {
      if (!user) {
        setLoadingChildren(false);
        return;
      }

      try {
        setLoadingChildren(true);
        const result = await getPatientsByUserId(user.id);

        if (result.success && result.patients) {
          const formattedChildren = result.patients.map(patient => ({
            id: patient.id,
            name: patient.name
          }));
          setChildren(formattedChildren);
        }
        
        // Load user-specific screening results
        const storageKey = `screeningResults_${user.id}`;
        const saved = localStorage.getItem(storageKey);
        if (saved) {
          const results = JSON.parse(saved);
          // Filter to ensure we only show this user's results
          const userResults = results.filter(r => r.userId === user.id);
          setAllResults(userResults);
        } else {
          setAllResults([]);
        }
      } catch (error) {
        console.error('Error fetching children:', error);
      } finally {
        setLoadingChildren(false);
      }
    };

    fetchChildren();
  }, [user]); // Removed addScreeningResult from dependencies to prevent infinite loops

  // Expose addScreeningResult to window for global access
  useEffect(() => {
    window.addScreeningResult = addScreeningResult;
    return () => {
      delete window.addScreeningResult;
    };
  }, [addScreeningResult]); // Use addScreeningResult instead of user since it's memoized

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
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric'
    });
  };

  // Memoize filtered & sorted results (latest first) to prevent unnecessary recalculations
  const filteredResults = useMemo(() => {
    const filtered = allResults.filter((result) => {
      if (selectedChild !== 'all' && result.childId.toString() !== selectedChild) {
        return false;
      }
      return true;
    });

    // Sort by timestamp (or date fallback) so the latest screening appears first
    return [...filtered].sort((a, b) => {
      const aTime = a.timestamp ? new Date(a.timestamp).getTime() : new Date(a.date).getTime();
      const bTime = b.timestamp ? new Date(b.timestamp).getTime() : new Date(b.date).getTime();
      return bTime - aTime;
    });
  }, [allResults, selectedChild]);
  
  // Function to add sample data for testing
  // Function to delete screening result - optimized to prevent lag
  const handleDeleteResult = useCallback((resultId, childName) => {
    if (!user) return;
    
    const targetResult = allResults.find(r => r.id === resultId);
    
    const confirmed = window.confirm(
      `Are you sure you want to delete this screening result for ${childName}?\n\n` +
      `This action cannot be undone!`
    );

    if (confirmed) {
      // Single state update - more efficient
      setAllResults(prev => {
        const updated = prev.filter(r => r.id !== resultId);
        // Save to user-specific localStorage
        const storageKey = `screeningResults_${user.id}`;
        try {
        localStorage.setItem(storageKey, JSON.stringify(updated));
        } catch (error) {
          console.error('Error saving to localStorage:', error);
        }
        window.dispatchEvent(new CustomEvent('screeningResultsUpdated', {
          detail: {
            userId: user.id,
            childId: targetResult?.childId
          }
        }));
        return updated;
      });
      
      // Show success message after state update
      setTimeout(() => {
      alert('Screening result deleted successfully.');
      }, 0);
    }
  }, [user, allResults]);

  return (
    <div style={{ background: 'var(--medical-gray-50)', minHeight: '100vh' }}>
      <Header />
      <main style={{ maxWidth: '1400px', margin: '0 auto', padding: 'var(--spacing-xl)' }}>
        {/* Modern Header Section */}
        <div style={{ marginBottom: 'var(--spacing-xl)' }}>
          <div style={{
            background: 'linear-gradient(135deg, #0066CC 0%, #00A896 100%)',
            borderRadius: 'var(--radius-lg)',
            padding: 'var(--spacing-2xl)',
            color: 'white',
            boxShadow: '0 8px 32px rgba(0, 102, 204, 0.2)',
            position: 'relative',
            overflow: 'hidden'
          }}>
            {/* Decorative background pattern */}
            <div style={{
              position: 'absolute',
              top: '-50px',
              right: '-50px',
              width: '200px',
              height: '200px',
              background: 'rgba(255, 255, 255, 0.1)',
              borderRadius: '50%',
              pointerEvents: 'none'
            }}></div>
            <div style={{
              position: 'absolute',
              bottom: '-30px',
              left: '-30px',
              width: '150px',
              height: '150px',
              background: 'rgba(255, 255, 255, 0.05)',
              borderRadius: '50%',
              pointerEvents: 'none'
            }}></div>
            
            <div style={{ position: 'relative', zIndex: 1 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--spacing-md)', marginBottom: 'var(--spacing-md)' }}>
                <div style={{
                  width: '64px',
                  height: '64px',
                  background: 'rgba(255, 255, 255, 0.2)',
                  borderRadius: 'var(--radius-md)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  backdropFilter: 'blur(10px)',
                  fontSize: '32px'
                }}>
                  📊
                </div>
                <div>
                  <h1 style={{ 
                    fontSize: '36px', 
                    fontWeight: '700', 
                    margin: 0,
                    letterSpacing: '-0.5px'
                  }}>
                    All Screening Results
                  </h1>
                  <p style={{ 
                    fontSize: '16px', 
                    margin: '8px 0 0 0',
                    opacity: 0.95,
                    fontWeight: '500'
                  }}>
                    View and manage all your children's screening results
                  </p>
                </div>
              </div>
              
              {/* Quick Stats */}
              <div style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(3, 1fr)',
                gap: 'var(--spacing-md)',
                marginTop: 'var(--spacing-lg)',
                paddingTop: 'var(--spacing-lg)',
                borderTop: '1px solid rgba(255, 255, 255, 0.2)'
              }}>
                <div>
                  <div style={{ fontSize: '24px', fontWeight: '700', marginBottom: '4px' }}>{filteredResults.length}</div>
                  <div style={{ fontSize: '13px', opacity: 0.9 }}>Total Screenings</div>
                </div>
                <div>
                  <div style={{ fontSize: '24px', fontWeight: '700', marginBottom: '4px' }}>{filteredResults.filter(r => r.risk === 'low').length}</div>
                  <div style={{ fontSize: '13px', opacity: 0.9 }}>Low Risk Results</div>
                </div>
                <div>
                  <div style={{ fontSize: '24px', fontWeight: '700', marginBottom: '4px' }}>{filteredResults.filter(r => r.risk === 'high').length}</div>
                  <div style={{ fontSize: '13px', opacity: 0.9 }}>High Risk Results</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Filters Section */}
        <div className="medical-card" style={{ marginBottom: 'var(--spacing-xl)' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 'var(--spacing-lg)' }}>
            <div className="medical-form-group">
              <label className="medical-label" htmlFor="child-filter">
                Filter by Child
              </label>
              <select
                id="child-filter"
                className="medical-input"
                value={selectedChild}
                onChange={(e) => setSelectedChild(e.target.value)}
              >
                <option value="all">All Children</option>
                {children.map(child => (
                  <option key={child.id} value={child.id.toString()}>
                    {child.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="medical-form-group">
              <label className="medical-label" htmlFor="period-filter">
                Time Period
              </label>
              <select
                id="period-filter"
                className="medical-input"
                value={filterPeriod}
                onChange={(e) => setFilterPeriod(e.target.value)}
              >
                <option value="all">All Time</option>
                <option value="month">Last Month</option>
                <option value="quarter">Last 3 Months</option>
                <option value="year">Last Year</option>
              </select>
            </div>
          </div>
        </div>

        {/* Stats Summary */}
        <div className="medical-stats-grid" style={{ marginBottom: 'var(--spacing-xl)' }}>
          <div className="medical-stat-card" style={{ borderLeftColor: 'var(--medical-primary)' }}>
            <div className="medical-stat-label">Total Screenings</div>
            <div className="medical-stat-value" style={{ color: 'var(--medical-primary)' }}>
              {filteredResults.length}
            </div>
            <div className="medical-stat-change positive">
              All time results
            </div>
          </div>
          
          <div className="medical-stat-card" style={{ borderLeftColor: 'var(--medical-success)' }}>
            <div className="medical-stat-label">Low Risk</div>
            <div className="medical-stat-value" style={{ color: 'var(--medical-success)' }}>
              {filteredResults.filter(r => r.risk === 'low').length}
            </div>
            <div className="medical-stat-change positive">
              ✓ Typical development
            </div>
          </div>
          
          <div className="medical-stat-card" style={{ borderLeftColor: 'var(--medical-warning)' }}>
            <div className="medical-stat-label">Medium Risk</div>
            <div className="medical-stat-value" style={{ color: 'var(--medical-warning)' }}>
              {filteredResults.filter(r => r.risk === 'medium').length}
            </div>
            <div className="medical-stat-change">
              ⚠️ Needs monitoring
            </div>
          </div>
          
          <div className="medical-stat-card" style={{ borderLeftColor: 'var(--medical-danger)' }}>
            <div className="medical-stat-label">High Risk</div>
            <div className="medical-stat-value" style={{ color: 'var(--medical-danger)' }}>
              {filteredResults.filter(r => r.risk === 'high').length}
            </div>
            <div className="medical-stat-change negative">
              🚨 Requires evaluation
            </div>
          </div>
        </div>

        {/* Results Section */}
        {filteredResults.length === 0 ? (
          <div className="medical-card" style={{ textAlign: 'center', padding: 'var(--spacing-2xl)' }}>
            <div style={{ fontSize: '64px', marginBottom: 'var(--spacing-md)' }}>📊</div>
            <h3 style={{ fontSize: '20px', fontWeight: '700', color: 'var(--medical-gray-900)', marginBottom: 'var(--spacing-sm)' }}>
              No Screening Results Yet
            </h3>
            <p style={{ color: 'var(--medical-gray-600)', marginBottom: 'var(--spacing-lg)' }}>
              Complete a screening to see results here.
            </p>
            <button
              className="medical-btn medical-btn-primary"
              onClick={() => navigate('/new-screening')}
            >
              Start New Screening
            </button>
          </div>
        ) : (
          <div style={{ display: 'grid', gap: 'var(--spacing-lg)' }}>
                {filteredResults.map((result) => (
                  <div key={result.id} className="result-card medical-card">
                    <div className="result-card-header">
                      <div className="result-card-title">
                        <h3>{result.childName}</h3>
                        <span className="result-date">{formatDate(result.date)}</span>
                      </div>
                      <span className={`risk-badge ${getRiskClass(result.risk)}`}>
                        {getRiskText(result.risk)}
                      </span>
                    </div>
                    
                    <div className="result-card-body">
                      {/* Patient Details Section */}
                      <div style={{ 
                        marginBottom: 'var(--spacing-lg)', 
                        padding: 'var(--spacing-md)', 
                        background: 'linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%)',
                        borderRadius: 'var(--radius-md)',
                        border: '1px solid var(--medical-gray-200)'
                      }}>
                        <h4 style={{ 
                          fontSize: '14px', 
                          fontWeight: '700', 
                          color: 'var(--medical-gray-700)',
                          marginBottom: 'var(--spacing-md)',
                          textTransform: 'uppercase',
                          letterSpacing: '0.5px'
                        }}>
                          Patient Information
                        </h4>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 'var(--spacing-sm)' }}>
                          <div>
                            <label style={{ fontSize: '12px', color: 'var(--medical-gray-600)', fontWeight: '600' }}>Name:</label>
                            <div style={{ fontSize: '16px', fontWeight: '600', color: 'var(--medical-gray-900)' }}>
                              {result.childName || 'N/A'}
                            </div>
                          </div>
                          <div>
                            <label style={{ fontSize: '12px', color: 'var(--medical-gray-600)', fontWeight: '600' }}>Patient ID:</label>
                            <div style={{ fontSize: '14px', color: 'var(--medical-gray-700)', fontFamily: 'monospace' }}>
                              {result.childId || 'N/A'}
                            </div>
                          </div>
                          {result.patientAge && (
                            <div>
                              <label style={{ fontSize: '12px', color: 'var(--medical-gray-600)', fontWeight: '600' }}>Age:</label>
                              <div style={{ fontSize: '14px', color: 'var(--medical-gray-700)' }}>
                                {result.patientAge}
                              </div>
                            </div>
                          )}
                          {result.patientGender && (
                            <div>
                              <label style={{ fontSize: '12px', color: 'var(--medical-gray-600)', fontWeight: '600' }}>Gender:</label>
                              <div style={{ fontSize: '14px', color: 'var(--medical-gray-700)' }}>
                                {result.patientGender}
                              </div>
                            </div>
                          )}
                        </div>
                      </div>

                      {/* Prediction Summary Section */}
                      <div style={{ 
                        marginBottom: 'var(--spacing-lg)', 
                        padding: 'var(--spacing-xl)', 
                        background: 'white',
                        borderRadius: 'var(--radius-md)',
                        border: '2px solid var(--medical-gray-200)',
                        boxShadow: '0 2px 8px rgba(0,0,0,0.05)'
                      }}>
                        <h3 style={{ 
                          fontSize: '24px', 
                          fontWeight: '700', 
                          color: 'var(--medical-gray-900)',
                          marginBottom: 'var(--spacing-lg)',
                          fontFamily: 'sans-serif'
                        }}>
                          Prediction Summary
                        </h3>
                        
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--spacing-md)' }}>
                          <div>
                            <span style={{ fontSize: '16px', color: 'var(--medical-gray-700)', fontWeight: '500' }}>Prediction:</span>
                            <span style={{ 
                              fontSize: '16px', 
                              color: 'var(--medical-gray-900)',
                              marginLeft: '8px',
                              fontWeight: '600'
                            }}>
                              {result.label || (result.verdict === 'Autistic Syndrome' ? 'ASD' : 'NON-ASD')}
                            </span>
                          </div>
                          
                          <div>
                            <span style={{ fontSize: '16px', color: 'var(--medical-gray-700)', fontWeight: '500' }}>Ensembled Probability (Final):</span>
                            <span style={{ 
                              fontSize: '16px', 
                              color: 'var(--medical-primary)',
                              marginLeft: '8px',
                              fontFamily: 'monospace',
                              fontWeight: '700'
                            }}>
                              {result.asdProbability !== undefined ? result.asdProbability.toFixed(6) : (result.confidence ? result.confidence.toFixed(6) : '0.000000')}
                            </span>
                            <span style={{ 
                              fontSize: '14px', 
                              color: 'var(--medical-gray-600)',
                              marginLeft: '8px',
                              fontStyle: 'italic'
                            }}>
                              (Used for verdict)
                            </span>
                          </div>
                          
                          {result.asdDecisionThreshold !== null && (
                            <div>
                              <span style={{ fontSize: '16px', color: 'var(--medical-gray-700)', fontWeight: '500' }}>Decision Threshold:</span>
                              <span style={{ 
                                fontSize: '16px', 
                                color: 'var(--medical-gray-900)',
                                marginLeft: '8px',
                                fontFamily: 'monospace'
                              }}>
                                {`${(result.asdDecisionThreshold * 100).toFixed(0)}% (ASD if ≥ threshold)`}
                              </span>
                            </div>
                          )}
                          
                          <div>
                            <span style={{ fontSize: '16px', color: 'var(--medical-gray-700)', fontWeight: '500' }}>Confidence Level:</span>
                            <span style={{ 
                              fontSize: '16px', 
                              color: result.confidenceLevel === 'High' ? 'var(--medical-success)' : 
                                     result.confidenceLevel === 'Medium' ? 'var(--medical-warning)' : 'var(--medical-gray-600)',
                              marginLeft: '8px',
                              fontWeight: '600'
                            }}>
                              {result.confidenceLevel || 'Not provided'}
                            </span>
                          </div>
                          
                          <div>
                            <span style={{ fontSize: '16px', color: 'var(--medical-gray-700)', fontWeight: '500' }}>Risk Level:</span>
                            <span style={{ 
                              fontSize: '16px', 
                              color: 'var(--medical-gray-900)',
                              marginLeft: '8px'
                            }}>
                              {result.riskLevel || result.risk || 'Not provided'}
                            </span>
                          </div>
                          
                          <div>
                            <span style={{ fontSize: '16px', color: 'var(--medical-gray-700)', fontWeight: '500' }}>Explanation:</span>
                            <span style={{ 
                              fontSize: '16px', 
                              color: 'var(--medical-gray-600)',
                              marginLeft: '8px'
                            }}>
                              {result.explanation || 'Not provided'}
                            </span>
                          </div>
                        </div>
                      </div>

                      {/* Additional Result Information */}
                      <div className="result-info-grid" style={{ marginBottom: 'var(--spacing-lg)' }}>
                        <div className="result-info-item">
                          <label>Verdict:</label>
                          <span className="verdict-text" style={{ 
                            fontWeight: '700',
                            color: result.verdict === 'Autistic Syndrome' ? 'var(--medical-danger)' : 'var(--medical-success)'
                          }}>
                            {result.verdict || 'N/A'}
                          </span>
                        </div>
                        <div className="result-info-item">
                          <label>Confidence Score:</label>
                          <span style={{ fontWeight: '600' }}>
                            {result.confidence ? `${(result.confidence * 100).toFixed(2)}%` : 'N/A'}
                          </span>
                        </div>
                        <div className="result-info-item">
                          <label>Score:</label>
                          <span>{result.score || 0}/100</span>
                        </div>
                        <div className="result-info-item">
                          <label>Duration:</label>
                          <span>{result.duration || 'N/A'}</span>
                        </div>
                        <div className="result-info-item">
                          <label>Screening Type:</label>
                          <span>{result.type || 'ASD Screening'}</span>
                        </div>
                        <div className="result-info-item">
                          <label>Timestamp:</label>
                          <span>{result.timestamp ? new Date(result.timestamp).toLocaleString() : 'N/A'}</span>
                        </div>
                      </div>
                      
                      {/* Model Predictions */}
                      {result.modelProbs && Object.keys(result.modelProbs).length > 0 && (
                        <div className="model-predictions" style={{ marginTop: 'var(--spacing-lg)', padding: 'var(--spacing-md)', background: 'var(--medical-gray-50)', borderRadius: 'var(--radius-md)' }}>
                          <h4 style={{ marginBottom: 'var(--spacing-md)', fontSize: '16px', fontWeight: '700', color: 'var(--medical-gray-900)' }}>
                            Model Predictions (ASD Probability):
                          </h4>
                          <div style={{ 
                            fontSize: '12px', 
                            color: 'var(--medical-gray-600)', 
                            marginBottom: 'var(--spacing-md)',
                            fontStyle: 'italic'
                          }}>
                            Individual base models: XGBoost, LightGBM, SVM, RandomForest | 
                            Ensembled: Logistic Regression + Calibration Classifier
                          </div>
                          <div style={{ 
                            fontSize: '12px', 
                            color: 'var(--medical-primary)', 
                            marginBottom: 'var(--spacing-md)',
                            fontWeight: '600',
                            padding: 'var(--spacing-xs)',
                            background: 'rgba(0, 102, 204, 0.1)',
                            borderRadius: 'var(--radius-sm)'
                          }}>
                            ⚠️ The <strong>Ensembled (Final)</strong> probability is the actual model output and is used to determine the final verdict (ASD vs Non-ASD).
                          </div>
                          <div className="model-probs-grid">
                            {[
                              ['XGBoost', result.modelProbs.XGBoost],
                              ['LightGBM', result.modelProbs.LightGBM],
                              ['SVM', result.modelProbs.SVM],
                              ['RandomForest', result.modelProbs.RandomForest],
                              ['Ensembled', result.modelProbs.Ensembled]
                            ].filter(([_, prob]) => prob !== undefined).map(([model, prob]) => {
                              const isEnsembled = model === 'Ensembled';
                              const numericProb = typeof prob === 'number' ? prob : parseFloat(prob || 0);
                              const probText = numericProb.toFixed(6);
                              const percentageText = `${(numericProb * 100).toFixed(2)}%`;
                              const barColor = numericProb >= 0.65
                                ? 'var(--medical-danger)'
                                : numericProb >= 0.5
                                  ? 'var(--medical-warning)'
                                  : 'var(--medical-success)';
                              return (
                                <div key={model} className="model-prob-item" style={{ 
                                  padding: 'var(--spacing-sm)', 
                                  background: isEnsembled ? 'linear-gradient(135deg, #e8f4f8 0%, #d0e8f0 100%)' : 'white',
                                  borderRadius: 'var(--radius-sm)',
                                  marginBottom: 'var(--spacing-xs)',
                                  border: isEnsembled ? '2px solid var(--medical-primary)' : '1px solid var(--medical-gray-200)'
                                }}>
                                  <div style={{
                                    display: 'grid',
                                    gridTemplateColumns: 'minmax(110px, 170px) 1fr 120px',
                                    alignItems: 'center',
                                    gap: 'var(--spacing-md)'
                                  }}>
                                    <span className="model-name" style={{
                                      fontWeight: isEnsembled ? '700' : '600',
                                      fontSize: '14px',
                                      color: isEnsembled ? 'var(--medical-primary)' : 'var(--medical-gray-900)'
                                    }}>
                                      {model}
                                      {isEnsembled && <span style={{ fontSize: '10px', marginLeft: '4px', opacity: 0.7 }}>(Final)</span>}
                                    </span>
                                    <div className="prob-bar" style={{
                                      height: isEnsembled ? '12px' : '10px',
                                      background: 'var(--medical-gray-200)',
                                      borderRadius: '4px',
                                      overflow: 'hidden'
                                    }}>
                                  <div 
                                    className="prob-bar-fill" 
                                        style={{
                                          width: `${numericProb * 100}%`,
                                          height: '100%',
                                          background: barColor,
                                          transition: 'width 0.3s ease',
                                          borderRight: isEnsembled ? '2px solid var(--medical-primary)' : 'none'
                                        }}
                                  ></div>
                                    </div>
                                    <div style={{
                                      textAlign: 'right',
                                      fontFamily: 'monospace',
                                      color: isEnsembled ? 'var(--medical-primary)' : 'var(--medical-gray-700)'
                                    }}>
                                      <div style={{ 
                                        fontWeight: '700', 
                                        fontSize: '14px', 
                                        letterSpacing: '0.5px',
                                        display: 'flex',
                                        alignItems: 'center',
                                        justifyContent: 'flex-end',
                                        gap: '6px'
                                      }}>
                                        <span style={{
                                          display: 'inline-block',
                                          width: '22px',
                                          height: '8px',
                                          borderRadius: '4px',
                                          background: barColor,
                                          boxShadow: '0 0 4px rgba(0,0,0,0.1)'
                                        }}></span>
                                        {percentageText}
                                      </div>
                                      <div style={{ fontSize: '11px', opacity: 0.7 }}>
                                        {probText}
                                      </div>
                                    </div>
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}

                      {/* Feature Importance Section */}
                      {result.featureImportance && Object.keys(result.featureImportance).length > 0 && (
                        <div className="feature-importance" style={{ marginTop: 'var(--spacing-lg)', padding: 'var(--spacing-md)', background: 'linear-gradient(135deg, #f0f8ff 0%, #e6f3ff 100%)', borderRadius: 'var(--radius-md)', border: '2px solid var(--medical-primary)' }}>
                          <h4 style={{ marginBottom: 'var(--spacing-md)', fontSize: '16px', fontWeight: '700', color: 'var(--medical-primary)' }}>
                            📊 Feature Importance Analysis
                          </h4>
                          <div style={{ 
                            fontSize: '12px', 
                            color: 'var(--medical-gray-600)', 
                            marginBottom: 'var(--spacing-md)',
                            fontStyle: 'italic'
                          }}>
                            Shows which eye-tracking features most influence the ASD prediction. Higher values indicate stronger influence.
                          </div>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--spacing-xs)' }}>
                            {Object.entries(result.featureImportance)
                              .sort(([, a], [, b]) => b - a) // Sort by importance (descending)
                              .map(([feature, importance]) => {
                                const importancePercent = (importance * 100).toFixed(2);
                                const featureLabels = {
                                  'fixation_count': 'Fixation Count',
                                  'avg_fixation_duration': 'Avg Fixation Duration',
                                  'saccade_count': 'Saccade Count',
                                  'avg_saccade_amplitude': 'Avg Saccade Amplitude',
                                  'blink_rate': 'Blink Rate',
                                  'smooth_pursuit_gain': 'Smooth Pursuit Gain',
                                  'gaze_variability': 'Gaze Variability'
                                };
                                const displayName = featureLabels[feature] || feature.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                                const barWidth = Math.max(5, importance * 100); // Minimum 5% width for visibility
                                
                                return (
                                  <div key={feature} style={{ 
                                    padding: 'var(--spacing-sm)', 
                                    background: 'white',
                                    borderRadius: 'var(--radius-sm)',
                                    border: '1px solid var(--medical-gray-200)'
                                  }}>
                                    <div style={{
                                      display: 'grid',
                                      gridTemplateColumns: '200px 1fr 80px',
                                      alignItems: 'center',
                                      gap: 'var(--spacing-md)'
                                    }}>
                                      <span style={{
                                        fontWeight: '600',
                                        fontSize: '13px',
                                        color: 'var(--medical-gray-900)'
                                      }}>
                                        {displayName}
                                      </span>
                                      <div style={{
                                        height: '20px',
                                        background: 'var(--medical-gray-200)',
                                        borderRadius: '4px',
                                        overflow: 'hidden',
                                        position: 'relative'
                                      }}>
                                        <div style={{
                                          width: `${barWidth}%`,
                                          height: '100%',
                                          background: `linear-gradient(90deg, var(--medical-primary) 0%, var(--medical-secondary) 100%)`,
                                          transition: 'width 0.3s ease',
                                          display: 'flex',
                                          alignItems: 'center',
                                          justifyContent: 'flex-end',
                                          paddingRight: '4px'
                                        }}>
                                          {barWidth > 15 && (
                                            <span style={{ fontSize: '10px', color: 'white', fontWeight: '600' }}>
                                              {importancePercent}%
                                            </span>
                                          )}
                                        </div>
                                      </div>
                                      <div style={{
                                        textAlign: 'right',
                                        fontFamily: 'monospace',
                                        fontSize: '12px',
                                        fontWeight: '600',
                                        color: 'var(--medical-primary)'
                                      }}>
                                        {barWidth <= 15 ? `${importancePercent}%` : ''}
                                      </div>
                                    </div>
                                  </div>
                                );
                              })}
                          </div>
                        </div>
                      )}
                    </div>
                    
                    <div className="result-card-actions" style={{ display: 'flex', gap: 'var(--spacing-sm)', flexWrap: 'wrap', marginTop: 'var(--spacing-md)' }}>
                      <button
                        className="medical-btn medical-btn-primary"
                        onClick={async () => {
                          try {
                            // Prepare data for PDF generation
                            const pdfData = {
                              patient_name: result.childName,
                              patient_id: result.childId,
                              patient_age: result.patientAge || '',
                              patient_gender: result.patientGender || '',
                              screening_type: result.type || 'ASD Screening',
                              verdict: result.verdict,
                              label: result.label || (result.verdict === 'Autistic Syndrome' ? 'ASD' : 'NON-ASD'),
                              confidence: result.confidence,
                              asd_probability: result.asdProbability || result.confidence,
                              confidence_level: result.confidenceLevel || 'Not provided',
                              risk_level: result.riskLevel || result.risk,
                              explanation: result.explanation || 'Not provided',
                              model_probs: result.modelProbs || {},
                              duration: result.duration,
                              timestamp: result.timestamp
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
                        📄 Generate & Download PDF Report
                      </button>
                      <button
                        className="medical-btn medical-btn-danger"
                        onClick={() => handleDeleteResult(result.id, result.childName)}
                        title="Delete this screening result"
                      >
                        🗑️ Delete
                      </button>
                    </div>
                  </div>
                ))}
          </div>
        )}
      </main>
    </div>
  );
};

export default AllResults;