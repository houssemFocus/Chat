import React, { useState, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';
import { Copy, Check, User, Bot, FileText, Image as ImageIcon, Download, Zap, Database, ThumbsUp, ThumbsDown, Wrench, ExternalLink, Brain } from 'lucide-react';
import { Message } from '../types';
import jsPDF from 'jspdf';
import html2canvas from 'html2canvas';
import { Document, Paragraph, TextRun, Packer, HeadingLevel } from 'docx';
import { saveAs } from 'file-saver';
import { ThinkingBlock } from './ThinkingBlock';
import { useTranslation } from '../i18n';
import { useNotification } from '../contexts/NotificationContext';
import { useChat } from '../contexts/ChatContext';

interface ChatMessageProps {
  message: Message;
  model?: string;
  conversationId?: string;
}

export const ChatMessage: React.FC<ChatMessageProps> = ({ message, model, conversationId }) => {
  const { t } = useTranslation();
  const { error: showError } = useNotification();
  const { settings } = useChat();
  const [copiedCode, setCopiedCode] = useState<string | null>(null);
  const [copiedMessage, setCopiedMessage] = useState(false);
  const [showSaveMenu, setShowSaveMenu] = useState(false);
  const [feedback, setFeedback] = useState<'good' | 'bad' | null>(null);
  const saveMenuRef = useRef<HTMLDivElement>(null);
  const messageContentRef = useRef<HTMLDivElement>(null);

  // Debug logging
  React.useEffect(() => {
    console.log('ChatMessage rendered:', {
      role: message.role,
      contentLength: message.content.length,
      content: message.content.substring(0, 50) + '...'
    });
  }, [message.content]);

  // Close save menu when clicking outside
  React.useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (saveMenuRef.current && !saveMenuRef.current.contains(event.target as Node)) {
        setShowSaveMenu(false);
      }
    };

    if (showSaveMenu) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => {
        document.removeEventListener('mousedown', handleClickOutside);
      };
    }
  }, [showSaveMenu]);

  const handleCopyCode = (code: string) => {
    navigator.clipboard.writeText(code);
    setCopiedCode(code);
    setTimeout(() => setCopiedCode(null), 2000);
  };

  const handleCopyMessage = () => {
    navigator.clipboard.writeText(message.content);
    setCopiedMessage(true);
    setTimeout(() => setCopiedMessage(false), 2000);
  };

  const handleFeedback = async (rating: 'good' | 'bad') => {
    // If already gave same feedback, toggle it off
    if (feedback === rating) {
      setFeedback(null);
      return;
    }

    setFeedback(rating);

    try {
      const response = await fetch('/api/feedback', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          messageId: message.id,
          rating,
          model: model || 'unknown',
          conversationId: conversationId || '',
        }),
      });

      if (!response.ok) {
        console.error('Failed to submit feedback');
      }
    } catch (error) {
      console.error('Error submitting feedback:', error);
    }
  };

  const handleSaveAsPDF = async () => {
    if (!messageContentRef.current) return;

    try {
      // Create a temporary container with better styling for PDF
      const tempContainer = document.createElement('div');
      tempContainer.style.position = 'absolute';
      tempContainer.style.left = '-9999px';
      tempContainer.style.top = '0';
      tempContainer.style.width = '210mm'; // A4 width
      tempContainer.style.padding = '20mm'; // Proper margins
      tempContainer.style.backgroundColor = '#ffffff';
      tempContainer.style.color = '#000000';
      tempContainer.style.fontFamily = 'Arial, sans-serif';
      tempContainer.style.fontSize = '14px';
      tempContainer.style.lineHeight = '1.6';
      tempContainer.innerHTML = messageContentRef.current.innerHTML;

      // Apply comprehensive styles for better rendering
      const allElements = tempContainer.querySelectorAll('*');
      allElements.forEach((el: any) => {
        el.style.color = '#000000';
        el.style.maxWidth = '100%';
        el.style.wordWrap = 'break-word';

        // Headers
        if (el.tagName === 'H1') {
          el.style.fontSize = '24px';
          el.style.fontWeight = 'bold';
          el.style.marginTop = '20px';
          el.style.marginBottom = '12px';
          el.style.pageBreakAfter = 'avoid';
        }
        if (el.tagName === 'H2') {
          el.style.fontSize = '20px';
          el.style.fontWeight = 'bold';
          el.style.marginTop = '18px';
          el.style.marginBottom = '10px';
          el.style.pageBreakAfter = 'avoid';
        }
        if (el.tagName === 'H3') {
          el.style.fontSize = '16px';
          el.style.fontWeight = 'bold';
          el.style.marginTop = '16px';
          el.style.marginBottom = '8px';
          el.style.pageBreakAfter = 'avoid';
        }

        // Paragraphs
        if (el.tagName === 'P') {
          el.style.marginTop = '8px';
          el.style.marginBottom = '8px';
          el.style.lineHeight = '1.6';
        }

        // Lists
        if (el.tagName === 'UL' || el.tagName === 'OL') {
          el.style.marginTop = '8px';
          el.style.marginBottom = '8px';
          el.style.paddingLeft = '24px';
          el.style.pageBreakInside = 'avoid';
        }
        if (el.tagName === 'LI') {
          el.style.marginBottom = '4px';
          el.style.lineHeight = '1.5';
        }

        // Inline code
        if (el.tagName === 'CODE' && el.parentElement?.tagName !== 'PRE') {
          el.style.backgroundColor = '#f3f4f6';
          el.style.color = '#1f2937';
          el.style.padding = '2px 6px';
          el.style.borderRadius = '4px';
          el.style.fontFamily = 'Courier New, monospace';
          el.style.fontSize = '13px';
        }

        // Code blocks
        if (el.tagName === 'PRE') {
          el.style.backgroundColor = '#1e1e1e';
          el.style.color = '#d4d4d4';
          el.style.padding = '16px';
          el.style.borderRadius = '8px';
          el.style.overflow = 'visible';
          el.style.marginTop = '12px';
          el.style.marginBottom = '12px';
          el.style.pageBreakInside = 'avoid';
          el.style.fontSize = '13px';
          el.style.lineHeight = '1.5';
        }

        // Tables
        if (el.tagName === 'TABLE') {
          el.style.borderCollapse = 'collapse';
          el.style.width = '100%';
          el.style.marginTop = '12px';
          el.style.marginBottom = '12px';
          el.style.pageBreakInside = 'avoid';
        }
        if (el.tagName === 'TH' || el.tagName === 'TD') {
          el.style.border = '1px solid #d1d5db';
          el.style.padding = '8px';
          el.style.textAlign = 'left';
        }
        if (el.tagName === 'TH') {
          el.style.backgroundColor = '#f3f4f6';
          el.style.fontWeight = 'bold';
        }

        // Blockquotes
        if (el.tagName === 'BLOCKQUOTE') {
          el.style.borderLeft = '4px solid #d1d5db';
          el.style.paddingLeft = '16px';
          el.style.marginLeft = '0';
          el.style.marginTop = '12px';
          el.style.marginBottom = '12px';
          el.style.color = '#6b7280';
        }
      });

      document.body.appendChild(tempContainer);

      // Wait for fonts and images to load
      await document.fonts.ready;
      await new Promise(resolve => setTimeout(resolve, 100));

      // Capture the content as canvas with higher quality
      const canvas = await html2canvas(tempContainer, {
        scale: 2, // Good quality without being too large
        useCORS: true,
        logging: false,
        backgroundColor: '#ffffff',
        windowWidth: tempContainer.scrollWidth,
        windowHeight: tempContainer.scrollHeight,
        removeContainer: false,
        imageTimeout: 0,
        allowTaint: false,
      });

      document.body.removeChild(tempContainer);

      // Create PDF with better settings
      const pdf = new jsPDF({
        orientation: 'portrait',
        unit: 'px',
        format: 'a4',
        compress: true,
        hotfixes: ['px_scaling'],
      });

      const pdfWidth = pdf.internal.pageSize.getWidth();
      const pdfHeight = pdf.internal.pageSize.getHeight();

      // Use smaller margins for more content space
      const margin = 40; // 40px margin
      const contentWidth = pdfWidth - (2 * margin);
      const contentHeight = pdfHeight - (2 * margin);

      // Calculate how to fit the canvas into PDF pages
      const scale = contentWidth / canvas.width;
      const scaledHeight = canvas.height * scale;

      // If content fits on one page, just add it
      if (scaledHeight <= contentHeight) {
        pdf.addImage(
          canvas.toDataURL('image/png', 1.0),
          'PNG',
          margin,
          margin,
          contentWidth,
          scaledHeight,
          undefined,
          'FAST'
        );
      } else {
        // Content needs multiple pages - split it intelligently
        let currentY = 0;
        let pageNum = 0;

        while (currentY < canvas.height) {
          if (pageNum > 0) {
            pdf.addPage();
          }

          // Calculate how much of the original canvas fits on this page
          const remainingHeight = canvas.height - currentY;
          const pageContentHeight = contentHeight / scale;
          const sliceHeight = Math.min(pageContentHeight, remainingHeight);

          // Create a slice of the canvas for this page
          const sliceCanvas = document.createElement('canvas');
          sliceCanvas.width = canvas.width;
          sliceCanvas.height = sliceHeight;

          const sliceCtx = sliceCanvas.getContext('2d');
          if (sliceCtx) {
            // Fill with white background
            sliceCtx.fillStyle = '#ffffff';
            sliceCtx.fillRect(0, 0, sliceCanvas.width, sliceCanvas.height);

            // Draw the slice from the main canvas
            sliceCtx.drawImage(
              canvas,
              0, currentY,           // Source x, y
              canvas.width, sliceHeight,  // Source width, height
              0, 0,                  // Dest x, y
              canvas.width, sliceHeight   // Dest width, height
            );

            // Add to PDF
            const sliceImgData = sliceCanvas.toDataURL('image/png', 1.0);
            const sliceScaledHeight = sliceHeight * scale;

            pdf.addImage(
              sliceImgData,
              'PNG',
              margin,
              margin,
              contentWidth,
              sliceScaledHeight,
              undefined,
              'FAST'
            );
          }

          currentY += sliceHeight;
          pageNum++;
        }
      }

      pdf.save('chat-response.pdf');
      setShowSaveMenu(false);
    } catch (error) {
      console.error('Error generating PDF:', error);
      setShowSaveMenu(false);
    }
  };

  const handleSaveAsDOC = async () => {
    try {
      const paragraphs: any[] = [];
      const lines = message.content.split('\n');
      let inCodeBlock = false;
      let codeBlockLines: string[] = [];

      for (let i = 0; i < lines.length; i++) {
        const line = lines[i];

        // Handle code blocks
        if (line.trim().startsWith('```')) {
          if (!inCodeBlock) {
            // Start of code block
            inCodeBlock = true;
            codeBlockLines = [];
            continue;
          } else {
            // End of code block - add all code lines with proper formatting
            if (codeBlockLines.length > 0) {
              // Add code block with background shading
              codeBlockLines.forEach((codeLine, idx) => {
                paragraphs.push(new Paragraph({
                  children: [
                    new TextRun({
                      text: codeLine || ' ',
                      font: 'Courier New',
                      size: 20,
                      color: '1f2937',
                    })
                  ],
                  spacing: {
                    before: idx === 0 ? 200 : 0,
                    after: idx === codeBlockLines.length - 1 ? 200 : 0,
                    line: 276, // 1.15 line spacing
                  },
                  shading: {
                    type: 'clear',
                    color: 'f3f4f6',
                    fill: 'f3f4f6',
                  },
                  indent: {
                    left: 360, // Indent code blocks
                  },
                }));
              });
            }
            inCodeBlock = false;
            codeBlockLines = [];
            continue;
          }
        }

        // If inside code block, collect lines
        if (inCodeBlock) {
          codeBlockLines.push(line);
          continue;
        }

        // Skip empty lines but add spacing
        if (!line.trim()) {
          paragraphs.push(new Paragraph({
            text: '',
            spacing: { before: 120, after: 120 },
          }));
          continue;
        }

        // Check for headers with page break before if needed
        if (line.startsWith('### ')) {
          paragraphs.push(new Paragraph({
            text: line.replace('### ', ''),
            heading: HeadingLevel.HEADING_3,
            spacing: { before: 280, after: 140 },
            pageBreakBefore: false,
          }));
          continue;
        } else if (line.startsWith('## ')) {
          paragraphs.push(new Paragraph({
            text: line.replace('## ', ''),
            heading: HeadingLevel.HEADING_2,
            spacing: { before: 320, after: 160 },
            pageBreakBefore: false,
          }));
          continue;
        } else if (line.startsWith('# ')) {
          paragraphs.push(new Paragraph({
            text: line.replace('# ', ''),
            heading: HeadingLevel.HEADING_1,
            spacing: { before: 360, after: 200 },
            pageBreakBefore: paragraphs.length > 0, // Page break before H1 if not first
          }));
          continue;
        }

        // Check for bullet points with proper indentation
        if (line.trim().startsWith('- ') || line.trim().startsWith('* ')) {
          const bulletText = line.trim().substring(2);

          // Parse inline formatting in bullet text
          const bulletRuns = parseInlineFormatting(bulletText);

          paragraphs.push(new Paragraph({
            children: bulletRuns,
            bullet: { level: 0 },
            spacing: { before: 120, after: 120, line: 360 },
          }));
          continue;
        }

        // Check for numbered lists
        const numberedMatch = line.trim().match(/^(\d+)\.\s+(.+)$/);
        if (numberedMatch) {
          const listText = numberedMatch[2];
          const listRuns = parseInlineFormatting(listText);

          paragraphs.push(new Paragraph({
            children: listRuns,
            numbering: { reference: 'default-numbering', level: 0 },
            spacing: { before: 120, after: 120, line: 360 },
          }));
          continue;
        }

        // Parse inline formatting for regular paragraphs
        const runs = parseInlineFormatting(line);

        paragraphs.push(new Paragraph({
          children: runs,
          spacing: { before: 140, after: 140, line: 360 }, // 1.5 line spacing
        }));
      }

      // Helper function to parse inline formatting
      function parseInlineFormatting(text: string): any[] {
        const runs: any[] = [];
        const boldPattern = /\*\*(.+?)\*\*/g;
        const italicPattern = /\*([^*]+?)\*/g;
        const codePattern = /`(.+?)`/g;

        const segments: Array<{ text: string, bold?: boolean, italic?: boolean, code?: boolean, start: number, end: number }> = [];

        // Find all bold segments
        let match;
        while ((match = boldPattern.exec(text)) !== null) {
          segments.push({ text: match[1], bold: true, start: match.index, end: match.index + match[0].length });
        }

        // Reset regex
        boldPattern.lastIndex = 0;

        // Find all italic segments (but not bold)
        const tempText = text.replace(/\*\*(.+?)\*\*/g, (m) => ' '.repeat(m.length));
        while ((match = italicPattern.exec(tempText)) !== null) {
          segments.push({ text: match[1], italic: true, start: match.index, end: match.index + match[0].length });
        }

        // Find all code segments
        const codeMatches = text.matchAll(codePattern);
        for (const match of codeMatches) {
          if (match.index !== undefined) {
            segments.push({ text: match[1], code: true, start: match.index, end: match.index + match[0].length });
          }
        }

        // Sort segments by position
        segments.sort((a, b) => a.start - b.start);

        // Build text runs
        let lastEnd = 0;
        segments.forEach(segment => {
          // Add text before this segment
          if (segment.start > lastEnd) {
            const plainText = text.substring(lastEnd, segment.start);
            // Remove markdown symbols
            const cleanText = plainText.replace(/\*\*/g, '').replace(/`/g, '');
            if (cleanText) {
              runs.push(new TextRun({
                text: cleanText,
                size: 24,
                font: 'Calibri',
              }));
            }
          }

          // Add formatted segment
          runs.push(new TextRun({
            text: segment.text,
            bold: segment.bold,
            italics: segment.italic,
            font: segment.code ? 'Courier New' : 'Calibri',
            size: 24,
            shading: segment.code ? {
              type: 'clear',
              color: 'f3f4f6',
              fill: 'f3f4f6',
            } : undefined,
          }));

          lastEnd = segment.end;
        });

        // Add remaining text
        if (lastEnd < text.length) {
          const remainingText = text.substring(lastEnd);
          const cleanText = remainingText.replace(/\*\*/g, '').replace(/`/g, '');
          if (cleanText) {
            runs.push(new TextRun({
              text: cleanText,
              size: 24,
              font: 'Calibri',
            }));
          }
        }

        // If no formatting found, just add plain text
        if (runs.length === 0) {
          runs.push(new TextRun({
            text: text,
            size: 24,
            font: 'Calibri',
          }));
        }

        return runs;
      }

      // Create document with proper page settings
      const doc = new Document({
        sections: [{
          properties: {
            page: {
              margin: {
                top: 1440, // 1 inch = 1440 twips
                right: 1440,
                bottom: 1440,
                left: 1440,
              },
            },
          },
          children: paragraphs,
        }],
      });

      // Generate and save the document
      const blob = await Packer.toBlob(doc);
      saveAs(blob, 'chat-response.docx');
      setShowSaveMenu(false);
    } catch (error) {
      console.error('Error generating DOC:', error);
      setShowSaveMenu(false);
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  // Use displayContent for UI if available and non-empty, otherwise use content
  // This allows showing only user's text without file content in the UI
  const contentToDisplay = message.displayContent ? message.displayContent : message.content;

  return (
    <div className={`message ${message.role} ${message.role === 'assistant' && !message.isStreaming ? 'streaming-complete' : ''}`}>
      <div className="message-icon">
        {message.role === 'user' ? <User size={20} /> : <Bot size={20} />}
      </div>
      <div className="message-content">
        <div className="message-header">
          <span className="message-role">
            {message.role === 'user' ? t.you : t.assistant}
          </span>
          <div className="message-actions">
            <button
              className="copy-button"
              onClick={handleCopyMessage}
              title={t.copyMessage}
            >
              {copiedMessage ? <Check size={16} /> : <Copy size={16} />}
            </button>
            {message.role === 'assistant' && (
              <div className="save-button-wrapper" ref={saveMenuRef}>
                <button
                  className="save-button"
                  onClick={() => setShowSaveMenu(!showSaveMenu)}
                  title={t.saveAs}
                >
                  <Download size={16} />
                </button>
                {showSaveMenu && (
                  <div className="save-menu">
                    <button onClick={handleSaveAsPDF}>{t.saveAsPdf}</button>
                    <button onClick={handleSaveAsDOC}>{t.saveAsDoc}</button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
        {message.attachments && message.attachments.length > 0 && (
          <div className="message-attachments">
            {message.attachments.map((file, index) => (
              <div key={index}>
                {file.isImage && file.imageData ? (
                  <div className="message-image-attachment">
                    <img
                      src={`data:${file.mimeType};base64,${file.imageData}`}
                      alt={file.filename}
                      className="message-image"
                    />
                    <div className="message-image-caption">
                      <ImageIcon size={14} />
                      <span className="attachment-name">{file.filename}</span>
                      <span className="attachment-size">({formatFileSize(file.size)})</span>
                    </div>
                  </div>
                ) : (
                  <div className={`message-attachment ${file.useRag ? 'rag-enabled' : ''}`}>
                    <FileText size={14} />
                    <span className="attachment-name">{file.filename}</span>
                    <span className="attachment-size">({formatFileSize(file.size)})</span>
                    {file.useRag && (
                      <span className="rag-badge" title="Using RAG (Retrieval Augmented Generation) for semantic search">
                        <Database size={12} />
                        RAG
                      </span>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
        {message.role === 'assistant' && (
          <>
            {console.log('=== DEBUG: ChatMessage render for assistant ===')}
            {console.log('DEBUG: message.thinking:', message.thinking)}
            {console.log('DEBUG: Has thinking?', !!message.thinking)}
            {message.thinking && (
              <>
                {console.log('✓ DEBUG: Rendering ThinkingBlock')}
                <ThinkingBlock thinking={message.thinking} />
              </>
            )}
            {message.toolUsages && message.toolUsages.length > 0 && (
              <div className="agent-tool-usages" style={{ marginBottom: '12px', padding: '10px 14px', backgroundColor: 'var(--bg-tertiary)', border: '1px solid var(--border-color)', borderRadius: '10px', fontSize: '0.85rem' }}>
                <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', color: 'var(--accent-color)' }}>
                  <Wrench size={14} className={message.isStreaming && settings.agenticMode && message.toolUsages.some(t => t.status === 'running') ? 'pulsing' : ''} />
                  {message.isStreaming && settings.agenticMode && message.toolUsages.some(t => t.status === 'running') ? t.agentWorking : t.summary}
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                  {message.toolUsages.map((tool, idx) => (
                    <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <span style={{ color: tool.status === 'running' ? '#3b82f6' : '#10b981' }}>
                        {tool.status === 'running' ? '⏳' : '✓'}
                      </span>
                      <span style={{ fontFamily: 'inter, sans-serif', fontWeight: 500, color: '#374151' }}>
                        {tool.name === 'generate_pdf' ? 'Generate PDF Document' :
                          tool.name === 'generate_excel' ? 'Generate Excel Spreadsheet' :
                            tool.name === 'web_search' ? 'Web Search' :
                              tool.name === 'fetch_url_content' ? 'Fetch Webpage Content' :
                                tool.name.replace(/_/g, ' ')}
                      </span>
                      {tool.input && (
                        <span style={{ color: '#6b7280', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: '300px' }}>
                          ({Object.values(tool.input).map(String).join(', ')})
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
            {message.isStreaming && settings.agenticMode && (
              <div className="agent-working-container" style={{ margin: '12px 0 20px 0', maxWidth: '100%', padding: '16px' }}>
                <div className="agent-working-pulse-bg"></div>
                <div className="agent-working-animation" style={{ width: '48px', height: '48px', marginBottom: '12px' }}>
                  <div className="agent-working-circle"></div>
                  <div className="agent-working-circle-inner"></div>
                  <Brain size={24} className="agent-working-brain" />
                </div>
                <div className="agent-working-text" style={{ fontSize: '13px' }}>
                  {t.agentWorking}
                  <div className="agent-working-dots">
                    <span className="agent-working-dot"></span>
                    <span className="agent-working-dot"></span>
                    <span className="agent-working-dot"></span>
                  </div>
                </div>
              </div>
            )}
          </>
        )}
        {contentToDisplay && (
          <div className="message-text" ref={messageContentRef} dir="auto">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              rehypePlugins={[rehypeRaw]}
              components={{
                code({ className, children, ...props }: any) {
                  const match = /language-(\w+)/.exec(className || '');
                  const codeString = String(children).replace(/\n$/, '');
                  const inline = !match;

                  return !inline && match ? (
                    <div className="code-block">
                      <div className="code-header">
                        <span className="code-language">{match[1]}</span>
                        <button
                          className="copy-code-button"
                          onClick={() => handleCopyCode(codeString)}
                        >
                          {copiedCode === codeString ? (
                            <><Check size={14} /> {t.copied}</>
                          ) : (
                            <><Copy size={14} /> {t.copy}</>
                          )}
                        </button>
                      </div>
                      <SyntaxHighlighter
                        style={vscDarkPlus as any}
                        language={match[1]}
                        PreTag="div"
                        showLineNumbers={codeString.split('\n').length > 5}
                        wrapLines={true}
                        customStyle={{
                          margin: 0,
                          background: 'transparent',
                          padding: 0,
                        }}
                        codeTagProps={{
                          style: {
                            background: 'transparent',
                          }
                        }}
                        {...props}
                      >
                        {codeString}
                      </SyntaxHighlighter>
                    </div>
                  ) : (
                    <code className={className} {...props}>
                      {children}
                    </code>
                  );
                },
                // Enhanced link rendering with download support
                a({ href, children, ...props }: any) {
                  // Check if this is a download link from the document generator
                  const isDownloadLink = href && (
                    href.startsWith('/api/download/') ||
                    href.includes('/api/download/')
                  );

                  if (isDownloadLink) {
                    // Use relative URL - Caddy/proxy will route /api/* to the backend
                    // Extract just the /api/download/... path if it's a full URL
                    let downloadUrl = href;
                    if (href.includes('/api/download/')) {
                      const match = href.match(/\/api\/download\/[a-zA-Z0-9]+/);
                      if (match) {
                        downloadUrl = match[0];
                      }
                    }

                    return (
                      <a
                        href={downloadUrl}
                        className="download-link"
                        onClick={async (e) => {
                          e.preventDefault();
                          try {
                            const response = await fetch(downloadUrl);

                            if (!response.ok) {
                              // If response is not OK, try to parse JSON error
                              const contentType = response.headers.get("content-type");
                              if (contentType && contentType.includes("application/json")) {
                                const errorData = await response.json();
                                if (errorData.expired) {
                                  showError(t.fileExpired || 'File not found or has expired. Please generate it again.');
                                } else {
                                  showError(errorData.error || t.fileNotFoundServer || 'File not found on server.');
                                }
                              } else {
                                // Fallback for plain text or unstructured error
                                const textErr = await response.text();
                                showError(textErr || t.fileNotFoundServer || 'File not found on server.');
                              }
                              return;
                            }

                            // If OK, convert to blob and trigger download
                            const blob = await response.blob();
                            const downloadUrlObject = window.URL.createObjectURL(blob);
                            const tempLink = document.createElement('a');
                            tempLink.href = downloadUrlObject;

                            // Try to get filename from Content-Disposition header
                            const contentDisposition = response.headers.get('Content-Disposition');
                            let fileName = 'downloaded_file';
                            if (contentDisposition) {
                              const filenameRegex = /filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/;
                              const matches = filenameRegex.exec(contentDisposition);
                              if (matches != null && matches[1]) {
                                fileName = matches[1].replace(/['"]/g, '');
                              }
                            }

                            tempLink.setAttribute('download', fileName);
                            document.body.appendChild(tempLink);
                            tempLink.click();
                            tempLink.parentNode?.removeChild(tempLink);
                            window.URL.revokeObjectURL(downloadUrlObject);

                          } catch (error) {
                            console.error('Download error:', error);
                            showError('Error downloading file. Please try again.');
                          }
                        }}
                        {...props}
                      >
                        <Download size={14} />
                        <span>{children}</span>
                      </a>
                    );
                  }

                  return (
                    <a
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="external-link"
                      {...props}
                    >
                      {children}
                      <ExternalLink size={12} style={{ marginLeft: '4px', display: 'inline-block', verticalAlign: 'middle', opacity: 0.7 }} />
                    </a>
                  );
                },
                // Enhanced table rendering
                table({ children, ...props }: any) {
                  return (
                    <div style={{ overflowX: 'auto', margin: '16px 0' }}>
                      <table {...props}>{children}</table>
                    </div>
                  );
                },
                // Enhanced blockquote rendering
                blockquote({ children, ...props }: any) {
                  return (
                    <blockquote {...props}>
                      {children}
                    </blockquote>
                  );
                },
              }}
            >
              {contentToDisplay}
            </ReactMarkdown>
          </div>
        )}

        {/* Standalone Download Button directly from Tool Result, rendered below the message */}
        {message.role === 'assistant' && !message.isStreaming && message.toolUsages?.map((tool, idx) => {
          let downloadData = null;
          if (tool.status === 'complete' && tool.result) {
            try {
              let resultObj = tool.result;
              if (typeof resultObj === 'string') {
                resultObj = JSON.parse(resultObj as string);
              }
              if (typeof resultObj === 'object' && resultObj !== null && 'file_id' in resultObj) {
                downloadData = resultObj as any;
              }
            } catch (e) {
              // Ignore parse errors
            }
          }

          if (downloadData && downloadData.file_id) {
            const compiledUrl = `/api/download/${downloadData.file_id}`;
            return (
              <div key={`download-${idx}`} style={{ marginTop: '16px', marginBottom: '8px' }}>
                <a
                  href={compiledUrl}
                  className="download-link"
                  onClick={async (e) => {
                    e.preventDefault();
                    try {
                      const response = await fetch(compiledUrl);

                      if (!response.ok) {
                        showError('File not found or has expired. Please generate it again.');
                        return;
                      }

                      const blob = await response.blob();
                      const downloadUrlObject = window.URL.createObjectURL(blob);
                      const tempLink = document.createElement('a');
                      tempLink.href = downloadUrlObject;
                      tempLink.setAttribute('download', downloadData.filename || 'downloaded_file');
                      document.body.appendChild(tempLink);
                      tempLink.click();
                      tempLink.parentNode?.removeChild(tempLink);
                      window.URL.revokeObjectURL(downloadUrlObject);
                    } catch (error) {
                      console.error('Auto-download error:', error);
                      showError('Error downloading file. Please try again.');
                    }
                  }}
                >
                  <Download size={16} />
                  <span>Télécharger {downloadData.filename || 'le document'}</span>
                </a>
              </div>
            );
          }
          return null;
        })}

        {/* Token Usage Display for assistant messages */}
        {message.role === 'assistant' && message.tokenUsage && !message.isStreaming && (
          <div className="token-usage">
            <Zap size={12} className="token-icon" />
            <span className="token-label">{t.tokens}:</span>
            <span className="token-stat">
              <span className="token-value">{message.tokenUsage.prompt_tokens.toLocaleString()}</span>
              <span className="token-type">{t.inputTokens}</span>
            </span>
            <span className="token-separator">•</span>
            <span className="token-stat">
              <span className="token-value">{message.tokenUsage.completion_tokens.toLocaleString()}</span>
              <span className="token-type">{t.outputTokens}</span>
            </span>
            <span className="token-separator">•</span>
            <span className="token-stat">
              <span className="token-value token-total">{message.tokenUsage.total_tokens.toLocaleString()}</span>
              <span className="token-type">{t.totalTokens}</span>
            </span>
          </div>
        )}
        {/* Feedback Buttons for assistant messages */}
        {message.role === 'assistant' && !message.isStreaming && (
          <div className="feedback-buttons">
            <button
              className={`feedback-button ${feedback === 'good' ? 'active good' : ''}`}
              onClick={() => handleFeedback('good')}
              title={t.goodResponse}
            >
              <ThumbsUp size={14} />
            </button>
            <button
              className={`feedback-button ${feedback === 'bad' ? 'active bad' : ''}`}
              onClick={() => handleFeedback('bad')}
              title={t.badResponse}
            >
              <ThumbsDown size={14} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

