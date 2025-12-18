import React from 'react';

interface ArabicKeyboardProps {
  onKeyPress: (char: string) => void;
  onBackspace: () => void;
  onSpace: () => void;
  onClose: () => void;
  disabled?: boolean;
}

// Arabic keyboard layout - standard Arabic keyboard
const ARABIC_KEYBOARD_ROWS = [
  ['ذ', '١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩', '٠', '-', '='],
  ['ض', 'ص', 'ث', 'ق', 'ف', 'غ', 'ع', 'ه', 'خ', 'ح', 'ج', 'د'],
  ['ش', 'س', 'ي', 'ب', 'ل', 'ا', 'ت', 'ن', 'م', 'ك', 'ط'],
  ['ئ', 'ء', 'ؤ', 'ر', 'لا', 'ى', 'ة', 'و', 'ز', 'ظ'],
];

// Additional Arabic characters (diacritics and special chars)
const ARABIC_DIACRITICS = ['ً', 'ٌ', 'ٍ', 'َ', 'ُ', 'ِ', 'ّ', 'ْ'];

export const ArabicKeyboard: React.FC<ArabicKeyboardProps> = ({
  onKeyPress,
  onBackspace,
  onSpace,
  onClose,
  disabled = false,
}) => {
  const handleKeyClick = (char: string) => {
    if (!disabled) {
      onKeyPress(char);
    }
  };

  return (
    <div className="arabic-keyboard-container">
      <div className="arabic-keyboard-header">
        <span className="keyboard-title">لوحة المفاتيح العربية</span>
        <button
          type="button"
          className="keyboard-close-btn"
          onClick={onClose}
          title="Close keyboard"
        >
          ✕
        </button>
      </div>
      
      <div className="arabic-keyboard-body">
        {ARABIC_KEYBOARD_ROWS.map((row, rowIndex) => (
          <div key={rowIndex} className="keyboard-row">
            {row.map((char, charIndex) => (
              <button
                key={`${rowIndex}-${charIndex}`}
                type="button"
                className="keyboard-key"
                onClick={() => handleKeyClick(char)}
                disabled={disabled}
              >
                {char}
              </button>
            ))}
            {rowIndex === ARABIC_KEYBOARD_ROWS.length - 1 && (
              <button
                type="button"
                className="keyboard-key backspace-key"
                onClick={onBackspace}
                disabled={disabled}
                title="Backspace"
              >
                ⌫
              </button>
            )}
          </div>
        ))}
        
        {/* Diacritics row */}
        <div className="keyboard-row diacritics-row">
          {ARABIC_DIACRITICS.map((char, index) => (
            <button
              key={`diacritic-${index}`}
              type="button"
              className="keyboard-key diacritic-key"
              onClick={() => handleKeyClick(char)}
              disabled={disabled}
              title="Diacritic"
            >
              ـ{char}
            </button>
          ))}
        </div>
        
        {/* Space bar row */}
        <div className="keyboard-row space-row">
          <button
            type="button"
            className="keyboard-key space-key"
            onClick={onSpace}
            disabled={disabled}
          >
            مسافة
          </button>
        </div>
      </div>
    </div>
  );
};

