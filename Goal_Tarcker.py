#!/usr/bin/env python3
"""
GoalSpark - Modern Desktop GUI Goal Tracker
Uses PyQt6 for beautiful, responsive UI with cards, stats, and templates
"""

import sys
import json
import os
import random
from datetime import datetime, date
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QTextEdit, QComboBox, QMessageBox,
    QTabWidget, QFrame, QScrollArea, QGridLayout, QSpacerItem, QSizePolicy,
    QDialog, QDialogButtonBox, QFileDialog
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon, QFont, QPixmap, QPainter, QColor, QLinearGradient, QBrush, QPalette
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtSvgWidgets import QSvgWidget

# ----------------------------
# DATA MODELS
# ----------------------------

class Goal:
    def __init__(self, title="", description="", frequency="daily", category="fitness", reminder_time="morning"):
        self.id = str(int(datetime.now().timestamp() * 1000))
        self.title = title
        self.description = description
        self.frequency = frequency
        self.category = category
        self.reminder_time = reminder_time
        self.created_at = datetime.now()
        self.completions = []
        self.streak = 0

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "frequency": self.frequency,
            "category": self.category,
            "reminder_time": self.reminder_time,
            "created_at": self.created_at.isoformat(),
            "completions": [c.isoformat() for c in self.completions],
            "streak": self.streak
        }

    @classmethod
    def from_dict(cls, data):
        goal = cls(
            data["title"], data["description"], data["frequency"],
            data["category"], data["reminder_time"]
        )
        goal.id = data["id"]
        goal.created_at = datetime.fromisoformat(data["created_at"])
        goal.completions = [datetime.fromisoformat(c) for c in data["completions"]]
        goal.streak = data["streak"]
        return goal

    def is_completed_today(self):
        today = date.today()
        return any(c.date() == today for c in self.completions)

    def complete(self):
        now = datetime.now()
        today = now.date()

        # Remove existing completion for today
        self.completions = [c for c in self.completions if c.date() != today]

        # Add new completion
        self.completions.append(now)
        self.completions.sort()

        # Update streak
        self._update_streak()

    def _update_streak(self):
        if not self.completions:
            self.streak = 0
            return

        completions_by_day = sorted({c.date() for c in self.completions})
        if len(completions_by_day) == 1:
            self.streak = 1
            return

        # Count consecutive days ending with today
        streak = 1
        current = date.today()

        for i in range(len(completions_by_day) - 1, 0, -1):
            if completions_by_day[i] == current:
                prev_day = completions_by_day[i-1]
                if (current - prev_day).days == 1:
                    streak += 1
                    current = prev_day
                else:
                    break
            else:
                break

        self.streak = streak

    def get_completion_rate(self):
        if not self.completions:
            return 0.0

        days_since_creation = (date.today() - self.created_at.date()).days
        if days_since_creation <= 0:
            return 100.0

        return min(100.0, (len(self.completions) / days_since_creation) * 100)

    def get_status(self):
        rate = self.get_completion_rate()
        if rate >= 80:
            return "on-track"
        elif rate >= 50:
            return "behind"
        else:
            return "at-risk"

# ----------------------------
# UI COMPONENTS
# ----------------------------

class CardWidget(QFrame):
    def __init__(self, parent=None, rounded=True, shadow=True):
        super().__init__(parent)
        self.setContentsMargins(0, 0, 0, 0)
        self.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 12px;
                border: 1px solid #e0e0e0;
                padding: 12px;
            }
        """)
        if shadow:
            self.setStyleSheet(self.styleSheet() + """
                QFrame {
                    background-color: white;
                    border-radius: 12px;
                    border: 1px solid #e0e0e0;
                    padding: 12px;
                    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
                }
            """)

class StatCard(CardWidget):
    def __init__(self, title, value, icon_path, color="#4ECDC4", parent=None):
        super().__init__(parent, shadow=True)
        layout = QVBoxLayout()
        layout.setSpacing(8)

        # Icon
        icon_label = QLabel()
        svg_widget = QSvgWidget(icon_path)
        svg_widget.setFixedSize(32, 32)
        icon_layout = QHBoxLayout()
        icon_layout.addWidget(svg_widget)
        icon_layout.addStretch()
        layout.addLayout(icon_layout)

        # Title
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 14px; color: #666;")
        layout.addWidget(title_label)

        # Value
        value_label = QLabel(str(value))
        value_label.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {color};")
        layout.addWidget(value_label)

        self.setLayout(layout)

class GoalCard(CardWidget):
    def __init__(self, goal, parent=None, on_complete=None, on_edit=None, on_delete=None):
        super().__init__(parent, shadow=True)
        self.goal = goal
        self.on_complete = on_complete
        self.on_edit = on_edit
        self.on_delete = on_delete

        layout = QVBoxLayout()
        layout.setSpacing(8)

        # Header
        header_layout = QHBoxLayout()
        title_label = QLabel(goal.title)
        title_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #333;")
        title_label.setWordWrap(True)
        header_layout.addWidget(title_label, 1)

        # Category badge
        category_label = QLabel(goal.category.capitalize())
        category_label.setStyleSheet(f"""
            background-color: #{self.get_category_color(goal.category)};
            color: white;
            border-radius: 8px;
            padding: 4px 8px;
            font-size: 10px;
            font-weight: bold;
        """)
        header_layout.addWidget(category_label)

        layout.addLayout(header_layout)

        # Description
        desc_label = QLabel(goal.description)
        desc_label.setStyleSheet("font-size: 12px; color: #666;")
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        # Progress bar
        progress_layout = QHBoxLayout()
        progress_layout.setSpacing(4)

        rate = int(goal.get_completion_rate())
        progress_bar = QFrame()
        progress_bar.setFixedHeight(6)
        progress_bar.setStyleSheet(f"""
            background-color: #e0e0e0;
            border-radius: 3px;
        """)
        progress_fill = QFrame(progress_bar)
        progress_fill.setFixedHeight(6)
        progress_fill.setStyleSheet(f"""
            background-color: {self.get_status_color(goal.get_status())};
            border-radius: 3px;
        """)
        progress_fill.setGeometry(0, 0, int(rate * 0.8), 6)

        progress_layout.addWidget(QLabel(f"{rate}%"), 0)
        progress_layout.addWidget(progress_bar, 1)
        progress_layout.addWidget(QLabel(f"{goal.streak}d"), 0)

        layout.addLayout(progress_layout)

        # Footer buttons
        footer_layout = QHBoxLayout()
        footer_layout.setSpacing(8)

        # Complete button
        complete_btn = QPushButton("✓ Complete" if not goal.is_completed_today() else "○ Undo")
        complete_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.get_status_color(goal.get_status()) if not goal.is_completed_today() else "#f0f0f0"};
                color: {'white' if not goal.is_completed_today() else '#333'};
                border: none;
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {self.get_status_color(goal.get_status(), hover=True) if not goal.is_completed_today() else "#e0e0e0"};
            }}
        """)
        complete_btn.clicked.connect(self._complete_clicked)
        footer_layout.addWidget(complete_btn)

        # Edit button
        edit_btn = QPushButton("✏️")
        edit_btn.setStyleSheet("""
            QPushButton {
                background-color: #f0f0f0;
                color: #666;
                border: none;
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
            }
        """)
        edit_btn.clicked.connect(self._edit_clicked)
        footer_layout.addWidget(edit_btn)

        # Delete button
        delete_btn = QPushButton("🗑")
        delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #f0f0f0;
                color: #666;
                border: none;
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
            }
        """)
        delete_btn.clicked.connect(self._delete_clicked)
        footer_layout.addWidget(delete_btn)

        layout.addLayout(footer_layout)

        self.setLayout(layout)

    def get_category_color(self, category):
        colors = {
            "fitness": "FF6B6B",
            "coding": "4ECDC4",
            "school": "96CEB4",
            "work": "FFEAA7",
            "finance": "DDA0DD",
            "health": "FFB347",
            "relationships": "FF69B4",
            "mindfulness": "B5EAD7",
            "creative": "C7CEEA",
            "community": "F0E68C",
            "travel": "87CEFA",
            "food": "FFD700",
            "home": "BDB76B",
            "environment": "3CB371",
            "career": "FF8C00",
            "language": "9370DB",
            "reading": "DEB887",
            "gaming": "FF1493",
            "parenting": "FFDAB9",
            "volunteering": "20B2AA"
        }
        return colors.get(category, "808080")

    def get_status_color(self, status, hover=False):
        base_colors = {
            "on-track": "#51CF66",
            "behind": "#FFC107",
            "at-risk": "#FF6B6B"
        }
        colors = {
            "on-track": "#51CF66" if not hover else "#4ECDC4",
            "behind": "#FFC107" if not hover else "#FFB347",
            "at-risk": "#FF6B6B" if not hover else "#FF4D4D"
        }
        return colors.get(status, "#808080")

    def _complete_clicked(self):
        if self.on_complete:
            self.on_complete(self.goal)

    def _edit_clicked(self):
        if self.on_edit:
            self.on_edit(self.goal)

    def _delete_clicked(self):
        if self.on_delete:
            self.on_delete(self.goal)

class EmptyStateWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)

        # Icon
        svg_widget = QSvgWidget("icons/empty.svg")
        svg_widget.setFixedSize(64, 64)
        layout.addWidget(svg_widget, alignment=Qt.AlignmentFlag.AlignCenter)

        # Text
        text_label = QLabel("No goals yet")
        text_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #333;")
        layout.addWidget(text_label, alignment=Qt.AlignmentFlag.AlignCenter)

        subtext_label = QLabel("Start tracking your progress by creating your first goal")
        subtext_label.setStyleSheet("font-size: 14px; color: #666;")
        layout.addWidget(subtext_label, alignment=Qt.AlignmentFlag.AlignCenter)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)

        use_template_btn = QPushButton("📋 Use Template")
        use_template_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1A252C;
            }
        """)
        button_layout.addWidget(use_template_btn)

        create_goal_btn = QPushButton("+ Create Goal")
        create_goal_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1A252C;
            }
        """)
        button_layout.addWidget(create_goal_btn)

        layout.addLayout(button_layout)

        self.setLayout(layout)
        self.use_template_btn = use_template_btn
        self.create_goal_btn = create_goal_btn

# ----------------------------
# MAIN WINDOW
# ----------------------------

class GoalTrackerApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.goals = []
        self.load_data()
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("GoalSpark - Track Your Progress")
        self.resize(1000, 700)

        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)

        # Header
        header_layout = QHBoxLayout()
        header_layout.setSpacing(16)

        title_label = QLabel("Your Goals")
        title_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #333;")
        header_layout.addWidget(title_label)

        header_layout.addStretch()

        templates_btn = QPushButton("📋 Templates")
        templates_btn.setStyleSheet("""
            QPushButton {
                background-color: white;
                color: #333;
                border: 1px solid #ddd;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #f5f5f5;
            }
        """)
        templates_btn.clicked.connect(self.show_templates)
        header_layout.addWidget(templates_btn)

        add_goal_btn = QPushButton("+ Add Goal")
        add_goal_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1A252C;
            }
        """)
        add_goal_btn.clicked.connect(self.add_goal)
        header_layout.addWidget(add_goal_btn)

        main_layout.addLayout(header_layout)

        # Stats dashboard
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(16)

        total_goals = len(self.goals)
        completed_today = sum(1 for g in self.goals if g.is_completed_today())
        best_streak = max((g.streak for g in self.goals), default=0)
        reminders = sum(1 for g in self.goals if g.reminder_time != "none")

        stats_layout.addWidget(StatCard("Total Goals", total_goals, "icons/goal.svg", "#4ECDC4"))
        stats_layout.addWidget(StatCard("Completed Today", completed_today, "icons/check.svg", "#51CF66"))
        stats_layout.addWidget(StatCard("Current Streak", f"{best_streak} days", "icons/calendar.svg", "#FF922B"))
        stats_layout.addWidget(StatCard("Reminders", reminders, "icons/bell.svg", "#8A2BE2"))

        main_layout.addLayout(stats_layout)

        # Goals container
        self.goals_container = QScrollArea()
        self.goals_container.setWidgetResizable(True)
        self.goals_container.setStyleSheet("border: none;")

        self.goals_widget = QWidget()
        self.goals_layout = QVBoxLayout(self.goals_widget)
        self.goals_layout.setSpacing(16)
        self.goals_layout.setContentsMargins(0, 0, 0, 0)

        self.goals_container.setWidget(self.goals_widget)

        main_layout.addWidget(self.goals_container)

        # Empty state or goals
        self.update_goals_display()

        # Status bar
        status_bar = self.statusBar()
        status_bar.showMessage(f"Loaded {total_goals} goals")

    def update_goals_display(self):
        # Clear existing goals
        for i in reversed(range(self.goals_layout.count())):
            widget = self.goals_layout.itemAt(i).widget()
            if widget:
                widget.deleteLater()

        if not self.goals:
            empty_state = EmptyStateWidget()
            empty_state.use_template_btn.clicked.connect(self.show_templates)
            empty_state.create_goal_btn.clicked.connect(self.add_goal)
            self.goals_layout.addWidget(empty_state)
        else:
            for goal in self.goals:
                goal_card = GoalCard(
                    goal,
                    on_complete=self.complete_goal,
                    on_edit=self.edit_goal,
                    on_delete=self.delete_goal
                )
                self.goals_layout.addWidget(goal_card)

    def show_templates(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Goal Templates")
        dialog.resize(800, 600)

        layout = QVBoxLayout(dialog)
        layout.setSpacing(16)

        # Categories tabs
        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #ddd;
                background: white;
                border-radius: 8px;
            }
            QTabBar::tab {
                background: #f5f5f5;
                padding: 8px 16px;
                margin-right: 4px;
                border: 1px solid #ddd;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: white;
                border-bottom: 2px solid #4ECDC4;
            }
        """)

        # Generate templates for each category
        for category in CATEGORIES:
            tab = QWidget()
            tab_layout = QVBoxLayout(tab)
            tab_layout.setSpacing(8)

            # Header
            header = QLabel(f"✨ {category.capitalize()} Templates")
            header.setStyleSheet("font-size: 16px; font-weight: bold; color: #333;")
            tab_layout.addWidget(header)

            # Templates grid
            grid_layout = QGridLayout()
            grid_layout.setSpacing(8)

            # Generate 4 random templates per category
            templates = self.generate_random_templates(category)
            row, col = 0, 0
            for title, desc, freq, reminder in templates:
                template_card = CardWidget()
                template_card.setStyleSheet("""
                    QFrame {
                        background-color: white;
                        border: 1px solid #ddd;
                        border-radius: 8px;
                        padding: 12px;
                    }
                """)

                template_layout = QVBoxLayout(template_card)
                template_layout.setSpacing(4)

                title_label = QLabel(title)
                title_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #333;")
                title_label.setWordWrap(True)
                template_layout.addWidget(title_label)

                desc_label = QLabel(desc)
                desc_label.setStyleSheet("font-size: 12px; color: #666;")
                desc_label.setWordWrap(True)
                template_layout.addWidget(desc_label)

                info_layout = QHBoxLayout()
                info_layout.setSpacing(4)
                freq_label = QLabel(freq)
                freq_label.setStyleSheet("background-color: #e0e0e0; border-radius: 4px; padding: 2px 6px; font-size: 10px;")
                info_layout.addWidget(freq_label)
                reminder_label = QLabel(reminder)
                reminder_label.setStyleSheet("background-color: #e0e0e0; border-radius: 4px; padding: 2px 6px; font-size: 10px;")
                info_layout.addWidget(reminder_label)
                info_layout.addStretch()

                template_layout.addLayout(info_layout)

                # Use template button
                use_btn = QPushButton("Use This Template")
                use_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #4ECDC4;
                        color: white;
                        border: none;
                        border-radius: 4px;
                        padding: 4px 8px;
                        font-size: 12px;
                    }
                    QPushButton:hover {
                        background-color: #3CB371;
                    }
                """)
                use_btn.clicked.connect(lambda _, t=title, d=desc, f=freq, r=reminder: self.use_template(t, d, f, r))

                template_layout.addWidget(use_btn)

                grid_layout.addWidget(template_card, row, col)
                col += 1
                if col > 1:
                    col = 0
                    row += 1

            tab_layout.addLayout(grid_layout)
            tabs.addTab(tab, category.capitalize())

        layout.addWidget(tabs)

        # Refresh button
        refresh_btn = QPushButton("🔄 Refresh Templates")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #f0f0f0;
                color: #333;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #e0e0e0;
            }
        """)
        refresh_btn.clicked.connect(lambda: self.refresh_templates(dialog))
        layout.addWidget(refresh_btn)

        # Close button
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(dialog.close)
        layout.addWidget(close_btn)

        dialog.exec()

    def generate_random_templates(self, category):
        """Generate 4 random templates for the given category"""
        if category not in TEMPLATES or not TEMPLATES[category]:
            category = "fitness"

        templates = []
        for _ in range(4):
            title, desc = random.choice(TEMPLATES[category])
            freq = random.choice(FREQUENCIES)
            reminder = random.choice(REMINDER_TIMES)
            templates.append((title, desc, freq, reminder))
        return templates

    def refresh_templates(self, dialog):
        """Refresh templates in the dialog"""
        dialog.close()
        self.show_templates()

    def use_template(self, title, description, frequency, reminder_time):
        """Use a template to create a new goal"""
        goal = Goal(title, description, frequency, "fitness", reminder_time)
        self.goals.append(goal)
        self.save_data()
        self.update_goals_display()
        self.statusBar().showMessage(f"Created goal: {title}")

    def add_goal(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Create New Goal")
        dialog.resize(500, 600)

        layout = QVBoxLayout(dialog)
        layout.setSpacing(16)

        # Form fields
        form_layout = QGridLayout()
        form_layout.setSpacing(8)

        # Title
        form_layout.addWidget(QLabel("Title:"), 0, 0)
        title_input = QLineEdit()
        form_layout.addWidget(title_input, 0, 1)

        # Description
        form_layout.addWidget(QLabel("Description:"), 1, 0)
        desc_input = QTextEdit()
        desc_input.setMaximumHeight(100)
        form_layout.addWidget(desc_input, 1, 1)

        # Category
        form_layout.addWidget(QLabel("Category:"), 2, 0)
        category_combo = QComboBox()
        category_combo.addItems(CATEGORIES)
        form_layout.addWidget(category_combo, 2, 1)

        # Frequency
        form_layout.addWidget(QLabel("Frequency:"), 3, 0)
        freq_combo = QComboBox()
        freq_combo.addItems(FREQUENCIES)
        form_layout.addWidget(freq_combo, 3, 1)

        # Reminder time
        form_layout.addWidget(QLabel("Reminder:"), 4, 0)
        reminder_combo = QComboBox()
        reminder_combo.addItems(REMINDER_TIMES)
        form_layout.addWidget(reminder_combo, 4, 1)

        layout.addLayout(form_layout)

        # Buttons
        button_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(dialog.reject)
        button_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Create Goal")
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3CB371;
            }
        """)
        save_btn.clicked.connect(lambda: self.save_new_goal(
            title_input.text().strip(),
            desc_input.toPlainText().strip(),
            category_combo.currentText(),
            freq_combo.currentText(),
            reminder_combo.currentText(),
            dialog
        ))
        button_layout.addWidget(save_btn)

        layout.addLayout(button_layout)

        dialog.exec()

    def save_new_goal(self, title, description, category, frequency, reminder_time, dialog):
        if not title:
            QMessageBox.warning(self, "Error", "Goal title cannot be empty!")
            return

        goal = Goal(title, description, frequency, category, reminder_time)
        self.goals.append(goal)
        self.save_data()
        self.update_goals_display()
        dialog.accept()
        self.statusBar().showMessage(f"Created goal: {title}")

    def edit_goal(self, goal):
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Goal")
        dialog.resize(500, 600)

        layout = QVBoxLayout(dialog)
        layout.setSpacing(16)

        # Form fields
        form_layout = QGridLayout()
        form_layout.setSpacing(8)

        # Title
        form_layout.addWidget(QLabel("Title:"), 0, 0)
        title_input = QLineEdit(goal.title)
        form_layout.addWidget(title_input, 0, 1)

        # Description
        form_layout.addWidget(QLabel("Description:"), 1, 0)
        desc_input = QTextEdit(goal.description)
        desc_input.setMaximumHeight(100)
        form_layout.addWidget(desc_input, 1, 1)

        # Category
        form_layout.addWidget(QLabel("Category:"), 2, 0)
        category_combo = QComboBox()
        category_combo.addItems(CATEGORIES)
        category_combo.setCurrentText(goal.category)
        form_layout.addWidget(category_combo, 2, 1)

        # Frequency
        form_layout.addWidget(QLabel("Frequency:"), 3, 0)
        freq_combo = QComboBox()
        freq_combo.addItems(FREQUENCIES)
        freq_combo.setCurrentText(goal.frequency)
        form_layout.addWidget(freq_combo, 3, 1)

        # Reminder time
        form_layout.addWidget(QLabel("Reminder:"), 4, 0)
        reminder_combo = QComboBox()
        reminder_combo.addItems(REMINDER_TIMES)
        reminder_combo.setCurrentText(goal.reminder_time)
        form_layout.addWidget(reminder_combo, 4, 1)

        layout.addLayout(form_layout)

        # Buttons
        button_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(dialog.reject)
        button_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Save Changes")
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #4ECDC4;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3CB371;
            }
        """)
        save_btn.clicked.connect(lambda: self.save_edited_goal(
            goal,
            title_input.text().strip(),
            desc_input.toPlainText().strip(),
            category_combo.currentText(),
            freq_combo.currentText(),
            reminder_combo.currentText(),
            dialog
        ))
        button_layout.addWidget(save_btn)

        layout.addLayout(button_layout)

        dialog.exec()

    def save_edited_goal(self, goal, title, description, category, frequency, reminder_time, dialog):
        if not title:
            QMessageBox.warning(self, "Error", "Goal title cannot be empty!")
            return

        goal.title = title
        goal.description = description
        goal.category = category
        goal.frequency = frequency
        goal.reminder_time = reminder_time
        self.save_data()
        self.update_goals_display()
        dialog.accept()
        self.statusBar().showMessage(f"Updated goal: {title}")

    def complete_goal(self, goal):
        goal.complete()
        self.save_data()
        self.update_goals_display()
        self.statusBar().showMessage(f"Goal completed: {goal.title}")

    def delete_goal(self, goal):
        reply = QMessageBox.question(
            self, "Delete Goal",
            f"Are you sure you want to delete '{goal.title}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.goals.remove(goal)
            self.save_data()
            self.update_goals_display()
            self.statusBar().showMessage(f"Deleted goal: {goal.title}")

    def load_data(self):
        """Load goals from JSON file"""
        try:
            if os.path.exists("data.json"):
                with open("data.json", "r") as f:
                    data = json.load(f)
                    self.goals = [Goal.from_dict(g) for g in data.get("goals", [])]
        except Exception as e:
            print(f"Error loading data: {e}")
            self.goals = []

    def save_data(self):
        """Save goals to JSON file"""
        try:
            data = {
                "goals": [g.to_dict() for g in self.goals]
            }
            with open("data.json", "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving data: {e}")

# ----------------------------
# ICONS (SVG strings)
# ----------------------------

# Create SVG icons as strings for embedded use
GOAL_SVG = '''
<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 5a3 3 0 0 0-5.997.125 4 4 0 0 0-2.526 5.778 6 6 0 0 0 .556 7.897 3 3 0 1 0 5.997-.125 4 4 0 0 0 2.526-5.777 6 6 0 0 0-.556-7.898Z"/>
  <path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.778 6 6 0 0 1-.556 7.897 3 3 0 1 1-5.997-.125 4 4 0 0 1-2.526-5.777 6 6 0 0 1 .556-7.898Z"/>
</svg>
'''

CHECK_SVG = '''
<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M20 6L9 17l-5-5"/>
</svg>
'''

CALENDAR_SVG = '''
<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>
  <line x1="16" y1="2" x2="16" y2="6"/>
  <line x1="8" y1="2" x2="8" y2="6"/>
  <line x1="3" y1="10" x2="21" y2="10"/>
</svg>
'''

BELL_SVG = '''
<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/>
  <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
</svg>
'''

EMPTY_SVG = '''
<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 5a3 3 0 0 0-5.997.125 4 4 0 0 0-2.526 5.778 6 6 0 0 0 .556 7.897 3 3 0 1 0 5.997-.125 4 4 0 0 0 2.526-5.777 6 6 0 0 0-.556-7.898Z"/>
  <path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.778 6 6 0 0 1-.556 7.897 3 3 0 1 1-5.997-.125 4 4 0 0 1-2.526-5.777 6 6 0 0 1 .556-7.898Z"/>
  <path d="M12 13h.01"/>
</svg>
'''

# ----------------------------
# CATEGORY ICONS (you can customize these)
# ----------------------------

CATEGORY_ICONS = {
    "fitness": "<svg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 5a3 3 0 0 0-5.997.125 4 4 0 0 0-2.526 5.778 6 6 0 0 0 .556 7.897 3 3 0 1 0 5.997-.125 4 4 0 0 0 2.526-5.777 6 6 0 0 0-.556-7.898Z'/><path d='M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.778 6 6 0 0 1-.556 7.897 3 3 0 1 1-5.997-.125 4 4 0 0 1-2.526-5.777 6 6 0 0 1 .556-7.898Z'/></svg>",
    "coding": "<svg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M10 2-1 6 6 1-6 1 1 6-6 1 1 6 6 1-1 6 1 6-6 1 6 1-6 1z'/></svg>",
    "school": "<svg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2'><path d='M12 5a3 3 0 0 0-5.997.125 4 4 0 0 0-2.526 5.778 6 6 0 0 0 .556 7.897 3 3 0 1 0 5.997-.125 4 4 0 0 0 2.526-5.777 6 6 0 0 0-.556-7.898Z'/><path d='M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.778 6 6 0 0 1-.556 7.897 3 3 0 1 1-5.997-.125 4 4 0 0 1-2.526-5.777 6 6 0 0 1 .556-7.898Z'/></svg>",
    # Add more as needed...
}

# ----------------------------
# CONFIGURATION
# ----------------------------

CATEGORIES = [
    "fitness", "coding", "school", "work", "finance", "health", 
    "relationships", "mindfulness", "creative", "community",
    "travel", "food", "home", "environment", "career",
    "language", "reading", "gaming", "parenting", "volunteering"
]

FREQUENCIES = ["daily", "weekly", "monthly"]
REMINDER_TIMES = ["morning", "afternoon", "evening"]

TEMPLATES = {
    "fitness": [
        ("30-min Cardio", "Run, cycle, or brisk walk for 30 minutes"),
        ("Strength Training", "Complete a full-body workout routine"),
        ("Stretch Daily", "10 minutes of yoga or mobility stretching"),
        ("10K Steps", "Walk at least 10,000 steps today")
    ],
    "coding": [
        ("Learn New Syntax", "Study a new language feature or library"),
        ("Fix a Bug", "Debug and resolve one open issue in your project"),
        ("Code Review", "Review a teammate's PR or open-source contribution"),
        ("Build Mini-Project", "Spend 45 mins building a small utility or app")
    ],
    "school": [
        ("Review Notes", "Go over lecture notes from the past week"),
        ("Flashcards", "Create & review 15 flashcards for upcoming test"),
        ("Assignment Prep", "Outline or draft one section of your assignment"),
        ("Group Study", "Join or host a 1-hour study session")
    ],
    "work": [
        ("Prioritize Tasks", "Plan top 3 priorities for the day before 9 AM"),
        ("Deep Work Block", "90 minutes of uninterrupted focused work"),
        ("Email Cleanup", "Process inbox to zero (archive, delete, respond)"),
        ("Weekly Retrospective", "Reflect on wins & improvements for the week")
    ],
    "finance": [
        ("Budget Review", "Track spending vs. budget for the week"),
        ("Save $10", "Put $10 (or more) into savings/investment"),
        ("Debt Payment", "Make an extra payment toward credit card or loan"),
        ("Financial Learning", "Read a finance article or watch a tutorial")
    ],
    "health": [
        ("Hydration Goal", "Drink 2.5L of water throughout the day"),
        ("Sleep 7+ Hours", "Track and aim for ≥7 hours of quality sleep"),
        ("Veggie Boost", "Eat 3+ servings of vegetables today"),
        ("Screen Break", "Take a 5-min break every hour from screens")
    ],
    "relationships": [
        ("Call a Loved One", "Have a meaningful call with family/friend"),
        ("Gratitude Message", "Send a thank-you or appreciation text"),
        ("Active Listening", "Practice 10 mins of deep listening in a convo"),
        ("Date Night Prep", "Plan or book something special for your partner")
    ],
    "mindfulness": [
        ("5-Min Meditation", "Use an app or quiet breathing for 5 minutes"),
        ("Gratitude Journal", "Write 3 things you're grateful for"),
        ("Digital Detox", "No screens 1 hour before bed"),
        ("Nature Walk", "Spend 20 mins outside—no phone, just observing")
    ],
    "creative": [
        ("Sketch/Doodle", "Free-draw for 10 minutes"),
        ("Write 200 Words", "Journal, story, or poem—just get ideas flowing"),
        ("Learn a Song", "Practice chords or lyrics on an instrument"),
        ("Photo Challenge", "Take 5 creative photos of your surroundings")
    ],
    "community": [
        ("Local News Check", "Read 1 article about your city/town"),
        ("Neighborhood Help", "Offer help to a neighbor (groceries, pet, etc.)"),
        ("Attend Event", "Join a local meetup, class, or workshop"),
        ("Support Small Biz", "Buy from a local business or leave a review")
    ],
    "travel": [
        ("Destination Research", "Spend 20 mins researching your next trip"),
        ("Local Exploration", "Visit a new park, café, or landmark nearby"),
        ("Language Phrase", "Learn 5 useful phrases in a target language"),
        ("Travel Journal", "Document memories or plans in a journal")
    ],
    "food": [
        ("Cook New Recipe", "Try one new dish or ingredient"),
        ("Meal Prep", "Prep 2+ healthy meals for the week ahead"),
        ("Mindful Eating", "Eat one meal without distractions"),
        ("Reduce Waste", "Use leftovers creatively or compost scraps")
    ],
    "home": [
        ("Declutter Zone", "Tidy one drawer, shelf, or corner for 15 mins"),
        ("Fix One Thing", "Repair or replace something broken at home"),
        ("Plant Care", "Water, prune, or repot your indoor plants"),
        ("Cozy Upgrade", "Add one small comfort (light, blanket, scent)")
    ],
    "environment": [
        ("Zero-Waste Swap", "Use a reusable bag, bottle, or container"),
        ("Energy Saver", "Turn off unused lights/appliances + unplug"),
        ("Recycle Right", "Sort & clean recyclables properly"),
        ("Eco Research", "Learn one sustainability tip or fact")
    ],
    "career": [
        ("Skill Practice", "Dedicate 30 mins to a professional skill"),
        ("LinkedIn Update", "Post, comment, or update your profile"),
        ("Mentorship", "Reach out to a mentor or mentee"),
        ("Portfolio Add", "Add a project, testimonial, or update")
    ],
    "language": [
        ("Duolingo Streak", "Complete one lesson in your target language"),
        ("Watch w/ Subtitles", "30 mins of show/film in target language"),
        ("Speak Aloud", "Record & replay yourself speaking 5 sentences"),
        ("Vocab Expansion", "Learn & use 5 new words in context")
    ],
    "reading": [
        ("20-Min Read", "Read any book, article, or essay for 20 mins"),
        ("Quote Journal", "Write down & reflect on a powerful quote"),
        ("Book Review", "Rate & summarize a recently finished book"),
        ("Library Visit", "Borrow or reserve a new title online/in-person")
    ],
    "gaming": [
        ("Skill Drill", "Practice aim, strategy, or mechanics for 30 mins"),
        ("Co-op Session", "Play with friends (no toxicity!)"),
        ("Game Journal", "Reflect: What did you learn/enjoy?"),
        ("Balance Check", "Set a timer—stop after planned time")
    ],
    "parenting": [
        ("1:1 Time", "15 mins of undivided attention with your child"),
        ("Family Ritual", "Do a shared routine (dinner, bedtime story)"),
        ("Patience Practice", "Pause & breathe before reacting to stress"),
        ("Celebrate Win", "Acknowledge one thing your child did well")
    ],
    "volunteering": [
        ("Donate Items", "Bag & schedule drop-off for clothes/toys"),
        ("Virtual Help", "Offer free expertise (tutoring, editing, etc.)"),
        ("Cause Research", "Learn about a nonprofit you care about"),
        ("Kindness Act", "Do one anonymous helpful thing for a stranger")
    ]
}

# ----------------------------
# MAIN FUNCTION
# ----------------------------

def main():
    app = QApplication(sys.argv)
    
    # Set application style
    app.setStyle("Fusion")
    
    # Set palette for modern look
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(240, 240, 240))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(33, 33, 33))
    palette.setColor(QPalette.ColorRole.Base, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(245, 245, 245))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(255, 255, 220))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(33, 33, 33))
    palette.setColor(QPalette.ColorRole.Text, QColor(33, 33, 33))
    palette.setColor(QPalette.ColorRole.Button, QColor(240, 240, 240))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(33, 33, 33))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 0, 0))
    palette.setColor(QPalette.ColorRole.Link, QColor(41, 128, 185))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(41, 128, 185))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)
    
    # Create and show window
    window = GoalTrackerApp()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()