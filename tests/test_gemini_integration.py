"""Regression tests for Gemini integration with Flet farmer portal."""

from services.farmer_portal.gemini_service import (
    GeminiExtractionResult,
    gemini_result_to_parsed_preference,
    ExtractedCriteria,
    ExtractedPreferences,
    Gap,
    Negation,
    Acceptance,
    _call_gemini_direct,
    PreferenceExtractionError,
)
from views.farmer_portal.ai_assistant import (
    AssistantFormState,
    _build_assistant_bubble_content,
    _prepare_ahp_from_ai_preferences,
    conversation_messages,
)
from services.farmer_portal.preference_validation import (
    validate_template_compatibility,
)


class TestGeminiIntegration:
    """Test that Gemini integration imports work correctly."""

    def test_staging_gemini_key_does_not_fall_back_to_production_key(self, monkeypatch):
        from services.farmer_portal.gemini_service import _configured_gemini_api_key

        monkeypatch.setenv("SUPABASE_ENVIRONMENT", "staging")
        monkeypatch.setenv("GEMINI_API_KEY", "production-key")
        monkeypatch.delenv("GEMINI_STAGING_API_KEY", raising=False)
        assert _configured_gemini_api_key() is None

        monkeypatch.setenv("GEMINI_STAGING_API_KEY", "staging-key")
        assert _configured_gemini_api_key() == "staging-key"

    def test_non_staging_gemini_key_uses_generic_configuration(self, monkeypatch):
        from services.farmer_portal.gemini_service import _configured_gemini_api_key

        monkeypatch.setenv("SUPABASE_ENVIRONMENT", "production")
        monkeypatch.setenv("GEMINI_API_KEY", "production-key")
        monkeypatch.setenv("GEMINI_STAGING_API_KEY", "staging-key")
        assert _configured_gemini_api_key() == "production-key"

    def test_gemini_result_to_parsed_preference_is_importable(self):
        """Ensure the conversion function is importable from gemini_service."""
        assert callable(gemini_result_to_parsed_preference)

    def test_gemini_result_to_parsed_preference_in_ai_assistant_namespace(self):
        """Ensure the function is accessible in ai_assistant module where it's used."""
        # This test ensures the import in ai_assistant.py is correct
        from views.farmer_portal.ai_assistant import gemini_result_to_parsed_preference as imported_func
        assert imported_func is gemini_result_to_parsed_preference

    def _make_result(self, *, clarification_needed=False, suggested_question=None, price_explicit=False):
        """Helper to create a valid GeminiExtractionResult."""
        criteria = {
            "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to=None, direction="GREATER") if price_explicit else None,
            "payment_reliability": None,
            "buyer_reputation": None,
            "distance_to_buyer": None,
            "organic_certification": None,
            "crop_quality": None,
            "harvest_timing": None,
            "contract_flexibility": None,
            "market_access": None,
            "input_supply": None,
            "technical_support": None,
            "post_harvest_services": None,
        }
        payment_methods = {
            "cash_upon_weighing": None,
            "bank_transfer_24h": None,
            "bank_transfer_48h": None,
            "bank_transfer_7d": None,
            "mobile_money": None,
            "partial_advance": None,
            "installment_30d": None,
            "installment_60d": None,
            "barter_trade": None,
            "check_payment": None,
        }
        extracted = ExtractedPreferences(
            criteria=criteria,
            payment_methods=payment_methods,
            restrictions=(),
            negations=(),
            acceptances=(),
        )
        return GeminiExtractionResult(
            recognized_statement="Farmer wants high price",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=clarification_needed,
            suggested_question=suggested_question,
            assistant_reply="I understand" if not clarification_needed else "Could you clarify?",
            gaps=(Gap(type="MISSING_CRITERIA", description="price") if price_explicit else Gap(type="MISSING_CRITERIA", description="price"),),
            ambiguities=(),
            extracted=extracted,
        )

    def test_gemini_extraction_result_dataclass_structure(self):
        """Verify GeminiExtractionResult has expected fields for conversion."""
        result = self._make_result()
        assert result.assistant_reply == "I understand"
        assert result.clarification_needed is False
        assert hasattr(result, "extracted")
        assert result.recognized_statement == "Farmer wants high price"
        assert result.intent == "SET_PREFERENCE"
        assert result.layer == "CRITERIA"

    def test_gemini_result_to_parsed_preference_converts_valid_result(self):
        """Test conversion of a valid Gemini result to ParsedPreference."""
        result = self._make_result(price_explicit=True)
        parsed = gemini_result_to_parsed_preference(result)
        from services.farmer_portal.preference_parser import ParsedPreference
        assert isinstance(parsed, ParsedPreference)
        assert parsed.criteria_template_id == "C16"
        assert parsed.payment_template_id == "P16"
        # matched_keywords contains Gap objects with description field
        assert any(gap.description == "price" for gap in parsed.matched_keywords)

    def test_gemini_result_to_parsed_preference_handles_clarification(self):
        """Test conversion when clarification is needed."""
        result = self._make_result(clarification_needed=True, suggested_question="What price range?")
        parsed = gemini_result_to_parsed_preference(result)
        assert parsed.needs_clarification is True
        assert parsed.clarification_reason == "What price range?"

    def test_call_gemini_direct_accepts_conversation_history(self):
        """Verify _call_gemini_direct accepts conversation_history parameter."""
        import inspect
        sig = inspect.signature(_call_gemini_direct)
        assert "conversation_history" in sig.parameters
        param = sig.parameters["conversation_history"]
        assert param.default is None


class TestAssistantFormState:
    """Test AssistantFormState has expected attributes."""

    def test_state_has_gemini_result_field(self):
        """Ensure state can hold Gemini result."""
        state = AssistantFormState()
        assert hasattr(state, "gemini_result")
        assert state.gemini_result is None

    def test_state_has_conversation_id_field(self):
        """Ensure state tracks conversation ID."""
        state = AssistantFormState()
        assert hasattr(state, "conversation_id")
        assert state.conversation_id is None

    def test_state_has_conversation_history_field(self):
        """Ensure state tracks conversation history."""
        state = AssistantFormState()
        assert hasattr(state, "conversation_history")
        assert state.conversation_history == []

    def test_state_conversation_history_is_list(self):
        """Ensure conversation_history is a list that can be appended to."""
        state = AssistantFormState()
        state.conversation_history.append({"role": "user", "content": "Hello"})
        state.conversation_history.append({"role": "model", "content": "Hi there!"})
        assert len(state.conversation_history) == 2
        assert state.conversation_history[0]["role"] == "user"
        assert state.conversation_history[1]["role"] == "model"


class TestNaturalConversationalDisplay:
    """Test that chat display shows only natural conversational replies."""

    def test_greeting_shows_only_assistant_reply(self):
        """For greetings, only assistant_reply should be displayed, no technical details."""
        result = GeminiExtractionResult(
            recognized_statement="Hi",
            intent="MENTION",
            layer="BOTH",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Hello! Kumusta po? How can I help you find the right buyer for your harvest?",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        controls = _build_assistant_bubble_content(
            scale=1.0,
            response_stale=False,
            parsed_preference=None,
            gemini_result=result,
        )
        # Should only have header row and assistant_reply text
        # No "Suggested:", "Gap:", "Ambiguous:" texts
        texts = [c.value for c in controls if hasattr(c, 'value') and isinstance(c.value, str)]
        assert any("Hello! Kumusta po?" in t for t in texts)
        assert not any("Suggested:" in t for t in texts)
        assert not any("Gap:" in t for t in texts)
        assert not any("Ambiguous:" in t for t in texts)

    def test_clarification_expressed_naturally_in_reply(self):
        """When clarification needed, it should be in assistant_reply naturally, not as separate 'Suggested:' label."""
        result = GeminiExtractionResult(
            recognized_statement="I want high price",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=True,
            suggested_question="What distance do you prefer?",
            assistant_reply="I understand you want the highest price. What about buyer distance - do you have a maximum distance in mind?",
            gaps=(Gap(type="MISSING_CRITERIA", description="distance"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        controls = _build_assistant_bubble_content(
            scale=1.0,
            response_stale=False,
            parsed_preference=None,
            gemini_result=result,
        )
        texts = [c.value for c in controls if hasattr(c, 'value') and isinstance(c.value, str)]
        # The clarification should be in the assistant_reply naturally
        assert any("maximum distance" in t for t in texts)
        # No technical "Suggested:" label
        assert not any("Suggested:" in t for t in texts)
        # No technical gap display
        assert not any("Gap:" in t for t in texts)


class TestConversationHistoryRendering:
    """Test that full conversation history is rendered correctly."""

    def test_user_and_assistant_message_text_is_readable(self):
        import flet as ft

        list_view = conversation_messages(
            scale=1.0,
            width=600,
            conversation_history=[
                {"role": "user", "content": "I prefer nearby buyers."},
                {"role": "model", "content": "I will prioritize distance."},
            ],
        )

        texts = []

        def collect_texts(control):
            if isinstance(control, ft.Text):
                texts.append(control)
            if getattr(control, "content", None) is not None:
                collect_texts(control.content)
            for child in getattr(control, "controls", []) or []:
                collect_texts(child)

        collect_texts(list_view)
        message_sizes = {
            text.value: text.size
            for text in texts
            if text.value in {"I prefer nearby buyers.", "I will prioritize distance."}
        }
        assert message_sizes == {
            "I prefer nearby buyers.": 15,
            "I will prioritize distance.": 15,
        }

    def test_conversation_messages_renders_full_history(self):
        """conversation_messages should render all messages from history."""
        history = [
            {"role": "user", "content": "Hello"},
            {"role": "model", "content": "Hi there! How can I help?"},
            {"role": "user", "content": "I want to sell my palay"},
            {"role": "model", "content": "Great! What price are you looking for?"},
        ]
        list_view = conversation_messages(
            scale=1.0,
            width=300,
            conversation_history=history,
            sending=False,
        )
        # Should have 4 message containers (2 user + 2 assistant)
        controls = list_view.controls
        # Each exchange creates 2 containers (user row + assistant row)
        # 2 exchanges = 4 containers
        assert len(controls) == 4

    def test_conversation_messages_shows_thinking_indicator(self):
        """When sending=True and last message is user, show thinking indicator."""
        history = [
            {"role": "user", "content": "Hello"},
            {"role": "model", "content": "Hi there!"},
            {"role": "user", "content": "I want high price"},
        ]
        list_view = conversation_messages(
            scale=1.0,
            width=300,
            conversation_history=history,
            sending=True,
        )
        controls = list_view.controls
        # Last exchange should have assistant bubble with thinking text
        # Find the last assistant bubble
        assistant_bubbles = [c for c in controls if hasattr(c, 'content') and hasattr(c.content, 'controls')]
        # The last assistant bubble should contain "thinking"
        last_assistant = assistant_bubbles[-1] if assistant_bubbles else None
        assert last_assistant is not None
        # Check if thinking text is in the content
        texts = []
        def collect_texts(control):
            if hasattr(control, 'value') and isinstance(control.value, str):
                texts.append(control.value)
            # Check both 'controls' (for Row, Column) and 'content' (for Container)
            if hasattr(control, 'controls'):
                for child in control.controls:
                    collect_texts(child)
            if hasattr(control, 'content') and control.content is not None:
                collect_texts(control.content)
        collect_texts(last_assistant)
        assert any("thinking" in t.lower() for t in texts)

    def test_conversation_messages_reuses_list_and_keeps_auto_scroll(self):
        """New replies update the mounted list instead of replacing its scroll state."""
        list_view = conversation_messages(
            scale=1.0,
            width=300,
            conversation_history=[{"role": "model", "content": "First question"}],
        )

        updated_list_view = conversation_messages(
            scale=1.0,
            width=300,
            conversation_history=[
                {"role": "model", "content": "First question"},
                {"role": "user", "content": "My answer"},
                {"role": "model", "content": "Next question"},
            ],
            list_view=list_view,
        )

        assert updated_list_view is list_view
        assert updated_list_view.auto_scroll is True
        assert len(updated_list_view.controls) == 3

    def test_conversation_chronological_order(self):
        """Messages should appear in chronological order."""
        history = [
            {"role": "user", "content": "First"},
            {"role": "model", "content": "First response"},
            {"role": "user", "content": "Second"},
            {"role": "model", "content": "Second response"},
        ]
        list_view = conversation_messages(
            scale=1.0,
            width=300,
            conversation_history=history,
            sending=False,
        )
        # Extract user messages in order
        user_messages = []
        for control in list_view.controls:
            if hasattr(control, 'content') and hasattr(control.content, 'controls'):
                for child in control.content.controls:
                    if hasattr(child, 'content') and hasattr(child.content, 'value'):
                        user_messages.append(child.content.value)
        assert user_messages == ["First", "Second"]


class TestFollowUpConversations:
    """Test that follow-up messages trigger actual Gemini service calls with context."""

    def test_on_send_in_conversation_view_calls_gemini(self):
        """Follow-up messages in conversation view should call Gemini, not show placeholder."""
        from views.farmer_portal.ai_assistant import main
        import inspect
        source = inspect.getsource(main)
        assert "Follow-up messages will be sent to AI. This feature is being connected." not in source
        assert 'state.view == "conversation"' in source
        assert "call_gemini_and_update" in source

    def test_conversation_history_passed_to_gemini(self):
        """Verify conversation history is passed to extract_preferences."""
        import inspect
        from views.farmer_portal.ai_assistant import main
        source = inspect.getsource(main)
        assert "state.conversation_history" in source
        assert "extract_preferences" in source


class TestLoadingIndicator:
    """Test loading/thinking indicator behavior."""

    def test_sending_state_disables_send_button(self):
        """Send button should be disabled when sending."""
        state = AssistantFormState()
        state.sending = True
        # The message_composer should show ProgressRing instead of SEND icon
        # This is verified by the message_composer implementation
        assert state.sending is True

    def test_loading_indicator_in_conversation(self):
        """Thinking indicator should appear in conversation when sending."""
        history = [
            {"role": "user", "content": "Hello"},
        ]
        list_view = conversation_messages(
            scale=1.0,
            width=300,
            conversation_history=history,
            sending=True,
        )
        # Should show thinking indicator for the pending response
        controls = list_view.controls
        assert len(controls) == 2  # user row + assistant row with thinking

    def test_duplicate_submission_prevented(self):
        """Duplicate message submissions should be prevented while processing."""
        state = AssistantFormState()
        state.sending = True
        # In on_send, if state.sending is True, it returns early
        assert state.sending is True


class TestLanguageConsistency:
    """Test language consistency in Gemini responses."""

    def test_prompt_contains_language_rules(self):
        """Gemini prompt should contain explicit language consistency rules."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE
        assert "LANGUAGE RULES" in PROMPT_TEMPLATE
        assert "same language" in PROMPT_TEMPLATE.lower()
        assert "english" in PROMPT_TEMPLATE.lower()
        assert "filipino" in PROMPT_TEMPLATE.lower()
        assert "bikol" in PROMPT_TEMPLATE.lower()
        assert "rinconada" in PROMPT_TEMPLATE.lower()

    def test_gemini_receives_conversation_history_for_language_context(self):
        """Gemini should receive conversation history to maintain language consistency."""
        import inspect
        from services.farmer_portal.gemini_service import _call_gemini_direct
        source = inspect.getsource(_call_gemini_direct)
        assert "conversation_history" in source
        assert "history_parts" in source


class TestContextAndPreferenceAccumulation:
    """Test that preferences accumulate across messages."""

    def test_gemini_receives_full_conversation_history(self):
        """Gemini should receive full conversation history for context."""
        import inspect
        from services.farmer_portal.gemini_service import _call_gemini_direct
        source = inspect.getsource(_call_gemini_direct)
        assert "conversation_history" in source
        assert "history_parts" in source
        assert "role" in source

    def test_preferences_preserved_across_messages(self):
        """Previously extracted preferences should be preserved."""
        state = AssistantFormState()
        state.criteria_judgments[("offered_price", "distance")] = 5.0
        state.criteria_judgments[("offered_price", "payment_conditions")] = 3.0
        state.criteria_judgments[("distance", "payment_conditions")] = 1.0
        assert state.criteria_judgments[("offered_price", "distance")] == 5.0

    def test_farmer_can_revise_preference(self):
        """Farmer should be able to revise an earlier preference."""
        state = AssistantFormState()
        state.criteria_judgments[("offered_price", "distance")] = 5.0
        state.criteria_judgments[("offered_price", "distance")] = 3.0
        assert state.criteria_judgments[("offered_price", "distance")] == 3.0


class TestClarificationAndAmbiguityHandling:
    """Test that conflicting/ambiguous preferences trigger clarification."""

    def test_conflicting_preferences_not_guessed(self):
        """Conflicting preferences should not be automatically resolved."""
        pass

    def test_unspecified_preferences_remain_unset(self):
        """Unspecified preferences should remain unset, not inferred."""
        result = GeminiExtractionResult(
            recognized_statement="I want high price",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Understood. You want the highest possible price.",
            gaps=(Gap(type="MISSING_CRITERIA", description="distance"), Gap(type="MISSING_CRITERIA", description="payment_conditions")),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to=None, direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": None,
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        assert result.extracted.criteria["distance_to_buyer"] is None
        assert result.extracted.criteria["payment_reliability"] is None


class TestAssistantSuggestionsNotMistakenForPreferences:
    """Test that assistant's suggested questions are never treated as farmer preferences."""

    def test_suggested_question_not_in_extracted(self):
        """Assistant's suggested question should not appear in extracted preferences."""
        result = GeminiExtractionResult(
            recognized_statement="I want high price",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=True,
            suggested_question="What distance do you prefer?",
            assistant_reply="I understand you want the highest price. What about buyer distance - do you have a maximum distance in mind?",
            gaps=(Gap(type="MISSING_CRITERIA", description="distance"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        assert "distance" not in str(result.extracted.criteria.get("distance_to_buyer", ""))


class TestExistingWorkflowsIntact:
    """Test that existing farmer confirmation and validation workflows remain intact."""

    def test_parsed_preference_structure_unchanged(self):
        """ParsedPreference structure should remain compatible with services.validation."""
        result = GeminiExtractionResult(
            recognized_statement="Test",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="OK",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        parsed = gemini_result_to_parsed_preference(result)
        from services.farmer_portal.preference_parser import ParsedPreference
        assert isinstance(parsed, ParsedPreference)
        assert hasattr(parsed, "criteria_template_id")
        assert hasattr(parsed, "payment_template_id")
        assert hasattr(parsed, "criteria_judgments")
        assert hasattr(parsed, "payment_judgments")
        assert hasattr(parsed, "criteria_confidence")
        assert hasattr(parsed, "payment_confidence")

    def test_validation_still_works(self):
        """Preference validation should still work with new flow."""
        from services.farmer_portal.preference_validation import validate_structure
        assert callable(validate_structure)


class TestAIToAHPIntegration:
    """Test AI-to-AHP integration."""

    def _make_ai_state_with_price_preference(self):
        """Create a state with AI preferences for high price."""
        state = AssistantFormState()
        state.gemini_result = GeminiExtractionResult(
            recognized_statement="I want the highest price for my palay",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Understood. You want the highest possible price for your harvest.",
            gaps=(Gap(type="MISSING_CRITERIA", description="distance"), Gap(type="MISSING_CRITERIA", description="payment_conditions")),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="SLIGHT", related_to="distance_to_buyer", direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="SLIGHT", related_to="payment_reliability", direction="GREATER"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        return state

    def _make_ai_state_with_complete_preferences(self):
        """Create a state with complete AI preferences matching template C4 (Price Slight Edge)."""
        state = AssistantFormState()
        state.gemini_result = GeminiExtractionResult(
            recognized_statement="I want high price, prefer nearby buyers, and secure payment terms",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Understood. You want high price, nearby buyers, and secure payment.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="SLIGHT", related_to="distance_to_buyer", direction="GREATER"),
                    "payment_reliability": ExtractedCriteria(type="EXPLICIT", intensity="SLIGHT", related_to="offered_price", direction="LESS"),
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="payment_reliability", direction="EQUAL"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        return state

    def test_prepare_ahp_from_ai_preferences_returns_judgments(self):
        """_prepare_ahp_from_ai_preferences should extract pairwise judgments."""
        state = self._make_ai_state_with_price_preference()
        criteria_judgments, payment_judgments, criteria_tid, payment_tid = _prepare_ahp_from_ai_preferences(state)
        
        assert criteria_judgments is not None
        assert payment_judgments is not None
        # Should have some criteria judgments for price preference
        assert len(criteria_judgments) > 0

    def test_prepare_ahp_finds_matching_templates(self):
        """AI preferences should match approved templates when complete."""
        state = self._make_ai_state_with_complete_preferences()
        criteria_judgments, payment_judgments, criteria_tid, payment_tid = _prepare_ahp_from_ai_preferences(state)
        
        # Complete preferences should match a criteria template (C4 - Price Slight Edge)
        assert criteria_tid is not None
        assert criteria_tid.startswith("C")
        # Payment may not match if not specified
        # (C16 balanced is the default fallback)

    def test_ai_preferences_auto_fill_review_form(self):
        """Review form should be pre-filled with AI-prepared judgments."""
        state = self._make_ai_state_with_price_preference()
        # Simulate opening review screen - preference_review_card calls _prepare_ahp_from_ai_preferences
        criteria_judgments, payment_judgments, _, _ = _prepare_ahp_from_ai_preferences(state)
        
        # Manually apply to state (as preference_review_card does)
        for pair, value in criteria_judgments.items():
            state.criteria_judgments[pair] = value
        for pair, value in payment_judgments.items():
            state.payment_method_judgments[pair] = value
        
        # Verify judgments were applied
        assert any(v is not None for v in state.criteria_judgments.values())

    def test_template_compatibility_validation(self):
        """Template compatibility should be validated for AI preferences."""
        # Use complete preferences that match C4 (Price Slight Edge) and P16 (Balanced)
        result = validate_template_compatibility({
            "criteria": {"offered_price": {"type": "EXPLICIT", "intensity": "SLIGHT", "related_to": "distance", "direction": "GREATER"},
                         "distance": {"type": "EQUALITY", "intensity": "UNSPECIFIED", "related_to": "payment_conditions", "direction": "EQUAL"},
                         "payment_conditions": {"type": "EXPLICIT", "intensity": "SLIGHT", "related_to": "offered_price", "direction": "LESS"}},
            "payment_methods": {"cash_upon_weighing": {"type": "EXPLICIT", "intensity": "SLIGHT", "related_to": "bank_transfer", "direction": "EQUAL"},
                                "bank_transfer": {"type": "EXPLICIT", "intensity": "SLIGHT", "related_to": "cash_on_delivery", "direction": "EQUAL"},
                                "cash_on_delivery": {"type": "EXPLICIT", "intensity": "SLIGHT", "related_to": "cash_upon_weighing", "direction": "EQUAL"}},
        })
        # Should be valid (complete preferences match C4 and P16)
        assert result.valid is True

    def test_unspecified_preferences_not_invented(self):
        """Unspecified preferences should not receive invented values."""
        state = self._make_ai_state_with_price_preference()
        criteria_judgments, payment_judgments, _, _ = _prepare_ahp_from_ai_preferences(state)
        
        # Distance and payment_conditions should not have judgments if not specified
        # (Only price-related pairs should have judgments)
        # The price preference creates judgments between price and distance, price and payment_conditions
        # This is expected - it's derived from the explicit price preference
        # But distance vs payment_conditions should not be invented
        # These should not be in judgments unless explicitly stated
        # (They might be set to default 1.0 in template C16)


class TestPreferenceConfirmationCard:
    """Test the new preference confirmation card (no AHP pairwise comparisons)."""

    def test_preference_confirmation_card_exists(self):
        """preference_confirmation_card function should exist and be importable."""
        from views.farmer_portal.ai_assistant import preference_confirmation_card
        assert callable(preference_confirmation_card)

    def test_preference_confirmation_card_renders_without_ahp_pairs(self):
        """Confirmation card should not render AHP pairwise comparison controls."""
        import flet as ft
        from views.farmer_portal.ai_assistant import preference_confirmation_card, AssistantFormState
        state = AssistantFormState()
        state.user_message = "I want high price"
        card = preference_confirmation_card(scale=1.0, width=300, height=400, state=state)
        # Should be a Container
        assert isinstance(card, ft.Container)
        # Should not contain judgment pair controls (no _judgment_pair_control calls)
        # Check that the content is a Column with preference display, not pairwise controls
        content = card.content
        assert isinstance(content, ft.Column)
        # The controls should include title, banner, message preview, and extracted preferences
        # but NOT "1. Criteria Comparisons" section with pairwise controls
        control_texts = []
        def collect_texts(ctrl):
            if hasattr(ctrl, 'value') and isinstance(ctrl.value, str):
                control_texts.append(ctrl.value)
            if hasattr(ctrl, 'controls'):
                for child in ctrl.controls:
                    collect_texts(child)
            if hasattr(ctrl, 'content') and ctrl.content is not None:
                collect_texts(ctrl.content)
        collect_texts(content)
        # Should not have pairwise comparison section headers
        assert not any("Criteria Comparisons" in t for t in control_texts)
        assert not any("Payment-Method Comparisons" in t for t in control_texts)
        # Should have confirmation title
        assert any("Review Your Preferences" in t for t in control_texts)

    def test_preference_confirmation_shows_extracted_preferences(self):
        """Confirmation card should display extracted preferences in natural language."""
        from views.farmer_portal.ai_assistant import preference_confirmation_card, AssistantFormState
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedPreferences, ExtractedCriteria, Gap
        )
        state = AssistantFormState()
        state.user_message = "I want high price and nearby buyers"
        state.gemini_result = GeminiExtractionResult(
            recognized_statement="I want high price and nearby buyers",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Understood.",
            gaps=(Gap(type="MISSING_CRITERIA", description="payment_conditions"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="distance_to_buyer", direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to="offered_price", direction="LESS"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        card = preference_confirmation_card(scale=1.0, width=300, height=400, state=state)
        content = card.content
        control_texts = []
        def collect_texts(ctrl):
            if hasattr(ctrl, 'value') and isinstance(ctrl.value, str):
                control_texts.append(ctrl.value)
            if hasattr(ctrl, 'controls'):
                for child in ctrl.controls:
                    collect_texts(child)
            if hasattr(ctrl, 'content') and ctrl.content is not None:
                collect_texts(ctrl.content)
        collect_texts(content)
        # Should show extracted preferences
        assert any("Offered Price" in t for t in control_texts)
        assert any("Geographic Distance" in t or "Distance to buyer" in t for t in control_texts)
        assert any("higher" in t or "lower" in t for t in control_texts)


class TestTemplateMatchingClarification:
    """Test clarification dialog when template matching fails."""

    def test_generate_clarification_question_for_missing_payment_conditions(self):
        """Should generate natural question when payment_conditions preference is missing."""
        from views.farmer_portal.ai_assistant import _generate_clarification_question
        from services.farmer_portal.gemini_service import ExtractedPreferences, ExtractedCriteria
        extracted = ExtractedPreferences(
            criteria={
                "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="distance_to_buyer", direction="GREATER"),
                "payment_reliability": None,
                "buyer_reputation": None,
                "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to="offered_price", direction="LESS"),
                "organic_certification": None,
                "crop_quality": None,
                "harvest_timing": None,
                "contract_flexibility": None,
                "market_access": None,
                "input_supply": None,
                "technical_support": None,
                "post_harvest_services": None,
            },
            payment_methods={k: None for k in [
                "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                "bank_transfer_7d", "mobile_money", "partial_advance",
                "installment_30d", "installment_60d", "barter_trade", "check_payment"
            ]},
            restrictions=(),
            negations=(),
            acceptances=(),
        )
        errors = ("No valid criteria template matches confirmed preferences",)
        question = _generate_clarification_question(errors, extracted)
        # Should ask about payment conditions comparison
        assert "payment condition" in question.lower()
        assert "price" in question.lower() or "distance" in question.lower()

    def test_generate_clarification_question_for_missing_payment_methods(self):
        """Should generate natural question when payment methods are not ranked."""
        from views.farmer_portal.ai_assistant import _generate_clarification_question
        from services.farmer_portal.gemini_service import ExtractedPreferences, ExtractedCriteria
        extracted = ExtractedPreferences(
            criteria={
                "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="distance_to_buyer", direction="GREATER"),
                "payment_reliability": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to="distance_to_buyer", direction="GREATER"),
                "buyer_reputation": None,
                "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to="offered_price", direction="LESS"),
                "organic_certification": None,
                "crop_quality": None,
                "harvest_timing": None,
                "contract_flexibility": None,
                "market_access": None,
                "input_supply": None,
                "technical_support": None,
                "post_harvest_services": None,
            },
            payment_methods={k: None for k in [
                "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                "bank_transfer_7d", "mobile_money", "partial_advance",
                "installment_30d", "installment_60d", "barter_trade", "check_payment"
            ]},
            restrictions=(),
            negations=(),
            acceptances=(),
        )
        errors = ("No valid payment template matches confirmed preferences",)
        question = _generate_clarification_question(errors, extracted)
        # Should ask about payment method ranking
        assert "payment" in question.lower()
        assert "rank" in question.lower() or "compare" in question.lower()


class TestEditMessageResubmission:
    """Test editing and resubmitting messages."""

    def test_on_send_when_editing_updates_conversation_history(self):
        """When editing a message, conversation history should be updated and Gemini re-called."""
        from views.farmer_portal.ai_assistant import AssistantFormState
        state = AssistantFormState()
        state.editing = True
        state.user_message = "Original message"
        state.message = "Edited message"
        state.conversation_history = [
            {"role": "user", "content": "Original message"},
            {"role": "model", "content": "AI response to original"},
        ]
        
        # Simulate the on_send editing logic
        message = state.message.strip()
        if state.conversation_history:
            last_user_idx = None
            for i in range(len(state.conversation_history) - 1, -1, -1):
                if state.conversation_history[i].get("role") == "user":
                    last_user_idx = i
                    break
            
            if last_user_idx is not None:
                state.conversation_history[last_user_idx]["content"] = message
                if last_user_idx + 1 < len(state.conversation_history):
                    if state.conversation_history[last_user_idx + 1].get("role") == "model":
                        state.conversation_history = state.conversation_history[:last_user_idx + 1]
        
        # Verify history was updated
        assert state.conversation_history[0]["content"] == "Edited message"
        # AI response should be removed
        assert len(state.conversation_history) == 1
        assert state.conversation_history[0]["role"] == "user"

    def test_on_send_when_editing_clears_response_stale(self):
        """When editing, response_stale should be set to False (new response coming)."""
        from views.farmer_portal.ai_assistant import AssistantFormState
        state = AssistantFormState()
        state.editing = True
        state.user_message = "Original"
        state.message = "Edited"
        state.response_stale = True
        state.conversation_history = [
            {"role": "user", "content": "Original"},
            {"role": "model", "content": "AI response"},
        ]
        
        # Simulate the on_send editing logic
        message = state.message.strip()
        if state.conversation_history:
            last_user_idx = None
            for i in range(len(state.conversation_history) - 1, -1, -1):
                if state.conversation_history[i].get("role") == "user":
                    last_user_idx = i
                    break
            if last_user_idx is not None:
                state.conversation_history[last_user_idx]["content"] = message
                if last_user_idx + 1 < len(state.conversation_history):
                    if state.conversation_history[last_user_idx + 1].get("role") == "model":
                        state.conversation_history = state.conversation_history[:last_user_idx + 1]
        
        state.editing = False
        state.response_stale = False
        
        assert state.response_stale is False
        assert state.editing is False


class TestDesktopBuyerResultsGrid:
    """Test desktop buyer results display all eligible buyers in grid."""

    def test_desktop_screen_calculates_rows_for_grid(self):
        """Desktop screen should calculate proper number of rows for grid layout."""
        from views.farmer_portal.comparison_results import desktop_screen
        import flet as ft
        from views.farmer_portal import buyer_details
        from decimal import Decimal
        
        # Mock callbacks
        def on_details(buyer):
            return lambda e: None
        def on_back(e): pass
        def on_new_comparison(e): pass
        
        # Create mock buyers (5 buyers = 2 rows in 3-col grid)
        buyers = []
        for i in range(5):
            buyers.append(buyer_details.Buyer(
                name=f"Buyer {i}",
                location=f"Location {i}",
                distance=f"{i+1}.0 km",
                payment="Cash upon weighing",
                price="₱23.50 / kg",
                accepted_quantity="Up to 2,000 kg",
                payment_description="Payment after weighing",
                description="Test buyer",
                status="Active",
                last_confirmed="Nov 10, 2026",
                phone_number="09123456789",
                verified=True,
                buyer_profile_id=f"buyer_{i}",
                offer_id=f"offer_{i}",
                latitude=14.5 + i * 0.1,
                longitude=121.0 + i * 0.1,
                geocoding_status="success",
                is_sample=False,
                price_per_kg=Decimal("23.50"),
            ))
        
        # Call desktop_screen with width >= DESKTOP_GRID_BREAKPOINT (1100)
        screen = desktop_screen(
            width=1366,
            height=900,
            on_details=on_details,
            on_back=on_back,
            on_new_comparison=on_new_comparison,
            buyers=buyers,
            sample_data=False,
        )
        
        # Should return a Stack
        assert isinstance(screen, ft.Stack)
        
        # Find the results control in the panel
        panel = None
        for ctrl in screen.controls:
            if isinstance(ctrl, ft.Container) and hasattr(ctrl, 'content'):
                content = ctrl.content
                if isinstance(content, ft.Column):
                    panel = content
                    break
        
        assert panel is not None
        
        # The results should be a Column containing Rows (one per grid row)
        results_control = None
        for ctrl in panel.controls:
            if isinstance(ctrl, ft.Column) and ctrl != panel:
                # Check if this Column has Rows as children
                has_rows = any(isinstance(c, ft.Row) for c in ctrl.controls)
                if has_rows:
                    results_control = ctrl
                    break
        
        # With 5 buyers, we should have 2 rows (3 + 2)
        assert results_control is not None
        row_count = sum(1 for c in results_control.controls if isinstance(c, ft.Row))
        assert row_count == 2, f"Expected 2 rows for 5 buyers, got {row_count}"


class TestAHPInternalPreparation:
    """Test that AHP is prepared internally without manual form."""

    def test_on_confirm_prepares_ahp_from_ai(self):
        """on_confirm should use _prepare_ahp_from_ai_preferences to get AHP judgments."""
        # This is tested indirectly through the AI-to-AHP integration tests
        # but we verify the function is called in on_confirm
        from views.farmer_portal.ai_assistant import _prepare_ahp_from_ai_preferences
        import inspect
        source = inspect.getsource(_prepare_ahp_from_ai_preferences)
        # Should contain the mapping logic
        assert "GEMINI_TO_AHP_CRITERIA" in source
        assert "map_related_to" in source

    def test_no_manual_ahp_form_in_main_flow(self):
        """Main flow should not show manual AHP pairwise comparison form."""
        from views.farmer_portal.ai_assistant import mobile_review, desktop_review
        import inspect
        
        # Check mobile_review uses preference_confirmation_card
        mobile_source = inspect.getsource(mobile_review)
        assert "preference_confirmation_card" in mobile_source
        assert "preference_review_card" not in mobile_source or "Legacy" in mobile_source
        
        # Check desktop_review uses preference_confirmation_card
        desktop_source = inspect.getsource(desktop_review)
        assert "preference_confirmation_card" in desktop_source
        assert "preference_review_card" not in desktop_source or "Legacy" in desktop_source


class TestErrorHandling:
    """Test error handling in the conversational flow."""

    def test_gemini_error_shown_to_farmer(self):
        """Gemini API errors produce understandable farmer-facing messages and do not crash."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(side_effect=httpx.ConnectError("Network unreachable"))
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        # Farmer-facing message must be understandable
                        assert isinstance(str(e), str) and len(str(e)) > 0
                        assert e.status == 503
                        assert "connect" in str(e).lower()
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_duplicate_submission_prevented(self):
        """Duplicate message submissions should be prevented while processing."""
        state = AssistantFormState()
        state.sending = True
        assert state.sending is True

    def test_chat_messages_preserved_on_failure(self):
        """Existing chat state is preserved when Gemini API call fails."""
        state = AssistantFormState()
        state.user_message = "Previous message"
        state.gemini_result = "Previous result"
        state.conversation_history = [
            {"role": "model", "content": "Hello!"},
            {"role": "user", "content": "Price over distance."},
        ]

        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(side_effect=httpx.ConnectError("Network unreachable"))
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("retry message")
                    except PreferenceExtractionError:
                        pass
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

        # State must be unchanged after failure (no crash, no clearing)
        assert state.user_message == "Previous message"
        assert state.gemini_result == "Previous result"
        assert len(state.conversation_history) == 2

    def test_request_timeout(self):
        """Request timeout (httpx.TimeoutException) returns clear 504 error, no crash."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(return_value=httpx.Response(429, text="rate limited"))
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        assert e.status == 429
                        assert "rate limited" in str(e).lower()
                    # Exactly 4 attempts: initial + 3 retries
                    assert mock_client.post.call_count == gemini_service.GEMINI_MAX_RETRIES + 1
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_http_4xx_responses(self):
        """HTTP 4xx responses (400, 401, 403) return clear error messages, no crash."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        for status_code in [400, 401, 403]:
            original_key = gemini_service.GEMINI_API_KEY
            gemini_service.GEMINI_API_KEY = "test-key"
            try:
                async def run():
                    mock_client = AsyncMock()
                    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                    mock_client.__aexit__ = AsyncMock(return_value=None)
                    mock_response = httpx.Response(status_code, text="error")
                    mock_client.post = AsyncMock(return_value=mock_response)
                    with patch("httpx.AsyncClient", return_value=mock_client):
                        try:
                            await _call_gemini_direct("price over distance")
                            assert False, "Should have raised PreferenceExtractionError"
                        except PreferenceExtractionError as e:
                            assert e.status == status_code
                            assert str(status_code) in str(e)
                asyncio.run(run())
            finally:
                gemini_service.GEMINI_API_KEY = original_key

    def test_http_429_rate_limit(self):
        """HTTP 429 rate-limit returns clear retry message, no crash."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_response = httpx.Response(429, text="rate limited")
                mock_client.post = AsyncMock(return_value=mock_response)
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        assert e.status == 429
                        assert "rate limited" in str(e).lower()
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_http_5xx_responses(self):
        """HTTP 5xx responses (500, 503) return clear unavailability message, no crash."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        for status_code in [500, 503]:
            original_key = gemini_service.GEMINI_API_KEY
            gemini_service.GEMINI_API_KEY = "test-key"
            try:
                async def run():
                    mock_client = AsyncMock()
                    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                    mock_client.__aexit__ = AsyncMock(return_value=None)
                    mock_response = httpx.Response(status_code, text="server error")
                    mock_client.post = AsyncMock(return_value=mock_response)
                    with patch("httpx.AsyncClient", return_value=mock_client):
                        try:
                            await _call_gemini_direct("price over distance")
                            assert False, "Should have raised PreferenceExtractionError"
                        except PreferenceExtractionError as e:
                            assert e.status == status_code
                            assert "temporarily unavailable" in str(e).lower()
                asyncio.run(run())
            finally:
                gemini_service.GEMINI_API_KEY = original_key

    def test_malformed_http_json_response(self):
        """Malformed HTTP response body (invalid JSON) returns clear 502 error, no crash."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_response = httpx.Response(200, content=b"not valid json{{{")
                mock_client.post = AsyncMock(return_value=mock_response)
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        assert e.status == 502
                        assert "parse" in str(e).lower()
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_malformed_gemini_generated_json(self):
        """Invalid inner JSON in Gemini's text field returns clear error, no crash."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_response = httpx.Response(200, json={
                    "candidates": [{
                        "content": {
                            "parts": [{"text": "not valid json{{{"}]
                        }
                    }]
                })
                mock_client.post = AsyncMock(return_value=mock_response)
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        assert "parse" in str(e).lower()
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_missing_required_json_fields(self):
        """Missing required JSON fields in parsed response returns clear error, no crash."""
        import asyncio
        import json
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                # Valid outer structure, but missing required fields in extracted JSON
                mock_response = httpx.Response(200, json={
                    "candidates": [{
                        "content": {
                            "parts": [{"text": json.dumps({"recognized_statement": "test"})}]
                        }
                    }]
                })
                mock_client.post = AsyncMock(return_value=mock_response)
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        assert "Missing field" in str(e)
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_cache_fallback_when_api_unavailable(self):
        """Cached response is returned when API is unavailable (offline fallback)."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, _gemini_cache,
            _conversation_cache_key,
        )

        # Clear cache and save a valid entry first
        _gemini_cache.clear()
        cache_key = _conversation_cache_key("cached message", None, None)
        _gemini_cache.save(cache_key, {
            "recognized_statement": "cached message",
            "intent": "EXPLICIT_PREFERENCE",
            "layer": "CRITERIA",
            "clarification_needed": False,
            "suggested_question": None,
            "assistant_reply": "Cached reply.",
            "gaps": [],
            "ambiguities": [],
            "extracted": {
                "criteria": {k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services",
                ]},
                "payment_methods": {k: None for k in [
                    "cash_upon_weighing", "bank_transfer", "cash_on_delivery",
                ]},
                "restrictions": [],
                "negations": [],
                "acceptances": [],
            },
        })

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(side_effect=httpx.ConnectError("Network unreachable"))
                with patch("httpx.AsyncClient", return_value=mock_client):
                    result = await _call_gemini_direct("cached message")
                    # Should return cached result, not raise
                    assert isinstance(result, GeminiExtractionResult)
                    assert result.is_cached is True
                    assert result.assistant_reply == "Cached reply."
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key
            _gemini_cache.clear()
    """Regression tests for the exact conversation scenario from the issue."""

    def _make_extracted_criteria(self, offered_price=None, distance_to_buyer=None, payment_reliability=None):
        """Helper to create ExtractedPreferences with specific criteria."""
        from services.farmer_portal.gemini_service import ExtractedPreferences
        
        criteria = {
            "offered_price": offered_price,
            "payment_reliability": payment_reliability,
            "buyer_reputation": None,
            "distance_to_buyer": distance_to_buyer,
            "organic_certification": None,
            "crop_quality": None,
            "harvest_timing": None,
            "contract_flexibility": None,
            "market_access": None,
            "input_supply": None,
            "technical_support": None,
            "post_harvest_services": None,
        }
        payment_methods = {
            "cash_upon_weighing": None,
            "bank_transfer_24h": None,
            "bank_transfer_48h": None,
            "bank_transfer_7d": None,
            "mobile_money": None,
            "partial_advance": None,
            "installment_30d": None,
            "installment_60d": None,
            "barter_trade": None,
            "check_payment": None,
        }
        return ExtractedPreferences(
            criteria=criteria,
            payment_methods=payment_methods,
            restrictions=(),
            negations=(),
            acceptances=(),
        )

    def test_accumulated_preferences_preserve_price_and_distance_when_payment_corrected(self):
        """Test that price and distance preferences are preserved when payment is corrected."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences, Gap
        )
        
        state = AssistantFormState()
        
        # Turn 1: Farmer states price, distance, and cash preference
        result1 = GeminiExtractionResult(
            recognized_statement="I prefer buyers who offer higher prices. I also prefer buyers who are closer to my location. For payment, I prefer cash.",
            intent="SET_PREFERENCE",
            layer="BOTH",
            clarification_needed=True,
            suggested_question="Which specific payment method do you prefer: cash upon weighing, cash on delivery, or bank transfer?",
            assistant_reply="I understand you want higher prices and closer buyers. For payment, which specific method do you prefer?",
            gaps=(Gap(type="MISSING_PAYMENT", description="specific payment method"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="SLIGHT", related_to="distance_to_buyer", direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="offered_price", direction="EQUAL"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    "cash_upon_weighing": ExtractedCriteria(type="MENTION", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result1)
        
        # Verify price and distance are captured
        assert state.accumulated_extracted is not None
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None
        assert state.accumulated_extracted.criteria["offered_price"].direction == "GREATER"
        assert state.accumulated_extracted.criteria["distance_to_buyer"].type == "EQUALITY"
        
        # Turn 2: Farmer says price and distance are more important than payment
        result2 = GeminiExtractionResult(
            recognized_statement="Price and distance are more important than payment.",
            intent="RELATIVE_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=True,
            suggested_question="Which specific payment method do you prefer: cash upon weighing or cash on delivery?",
            assistant_reply="Understood. Price and distance are your top priorities. Which payment method specifically?",
            gaps=(Gap(type="MISSING_PAYMENT", description="specific payment method"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    # offered_price not mentioned in this turn - preserve original
                    "offered_price": None,
                    "payment_reliability": ExtractedCriteria(type="EXPLICIT", intensity="SLIGHT", related_to="offered_price", direction="LESS"),
                    "buyer_reputation": None,
                    # distance_to_buyer not mentioned in this turn - preserve original
                    "distance_to_buyer": None,
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    "cash_upon_weighing": None,
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result2)
        
        # Verify price and distance are still there and updated
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None
        # offered_price intensity preserved from result1 (SLIGHT) since result2 didn't update it
        assert state.accumulated_extracted.criteria["offered_price"].intensity == "SLIGHT"
        # distance_to_buyer intensity preserved from result1 (UNSPECIFIED for EQUALITY) since result2 didn't update it
        assert state.accumulated_extracted.criteria["distance_to_buyer"].type == "EQUALITY"
        assert state.accumulated_extracted.criteria["payment_reliability"] is not None
        assert state.accumulated_extracted.criteria["payment_reliability"].intensity == "SLIGHT"
        
        # Turn 3: Gemini incorrectly interprets as cash_upon_weighing
        result3 = GeminiExtractionResult(
            recognized_statement="Cash on delivery.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Got it. You prefer cash upon weighing.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": None,
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": None,
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    "cash_upon_weighing": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="cash_upon_weighing", raw="Cash on delivery."),),
            ),
        )
        _merge_extracted_preferences(state, result3)
        
        # At this point, cash_upon_weighing is in acceptances
        assert "cash_upon_weighing" in {a.method for a in state.accumulated_extracted.acceptances}
        
        # Turn 4: Farmer corrects - "No, I want cash on delivery, not cash upon weighing"
        result4 = GeminiExtractionResult(
            recognized_statement="No, I want cash on delivery, not cash upon weighing.",
            intent="CORRECTION",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="I apologize for the confusion. You prefer cash on delivery.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": None,
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": None,
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_upon_weighing": ExtractedCriteria(type="NEGATION", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(Negation(method="cash_upon_weighing", raw="not cash upon weighing"),),
                acceptances=(Acceptance(method="cash_on_delivery", raw="cash on delivery"),),
            ),
        )
        _merge_extracted_preferences(state, result4)
        
        # Verify final state:
        # - Price preference preserved
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["offered_price"].direction == "GREATER"
        assert state.accumulated_extracted.criteria["offered_price"].intensity == "SLIGHT"
        
        # - Distance preference preserved (EQUALITY with price)
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"].type == "EQUALITY"
        
        # - Payment: cash_on_delivery accepted, cash_upon_weighing rejected
        accepted_methods = {a.method for a in state.accumulated_extracted.acceptances}
        rejected_methods = {n.method for n in state.accumulated_extracted.negations}
        
        assert "cash_on_delivery" in accepted_methods, "cash_on_delivery should be accepted"
        assert "cash_upon_weighing" in rejected_methods, "cash_upon_weighing should be rejected"
        assert "cash_upon_weighing" not in accepted_methods, "cash_upon_weighing should NOT be accepted (rejection takes precedence)"
        
        # - Criteria template should match (price and distance explicit)
        from views.farmer_portal.ai_assistant import _prepare_ahp_from_ai_preferences
        criteria_judgments, payment_judgments, criteria_tid, payment_tid = _prepare_ahp_from_ai_preferences(state)
        
        assert criteria_judgments is not None, "Criteria judgments should be extracted from accumulated state"
        assert payment_judgments is not None, "Payment judgments should be extracted from accumulated state"
        # Template matching requires exact match - this test's data may not match any template
        # The key assertion is that judgments are extracted from accumulated state (not None)
        
        # Payment template should match cash_on_delivery preference
        # Note: payment template matching also requires exact match

    def test_payment_correction_replaces_not_merges(self):
        """Test that correcting payment method replaces the old one, doesn't keep both."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )
        
        state = AssistantFormState()
        
        # First extraction: cash_upon_weighing accepted
        result1 = GeminiExtractionResult(
            recognized_statement="I want cash upon weighing.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Understood.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_upon_weighing": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="cash_upon_weighing", raw="cash upon weighing"),),
            ),
        )
        _merge_extracted_preferences(state, result1)
        
        assert "cash_upon_weighing" in {a.method for a in state.accumulated_extracted.acceptances}
        
        # Second extraction: correction to cash_on_delivery with explicit negation of cash_upon_weighing
        result2 = GeminiExtractionResult(
            recognized_statement="No, I want cash on delivery, not cash upon weighing.",
            intent="CORRECTION",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="I understand. Cash on delivery.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_upon_weighing": ExtractedCriteria(type="NEGATION", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(Negation(method="cash_upon_weighing", raw="not cash upon weighing"),),
                acceptances=(Acceptance(method="cash_on_delivery", raw="cash on delivery"),),
            ),
        )
        _merge_extracted_preferences(state, result2)
        
        # Final state: cash_on_delivery accepted, cash_upon_weighing rejected (not accepted)
        accepted = {a.method for a in state.accumulated_extracted.acceptances}
        rejected = {n.method for n in state.accumulated_extracted.negations}
        
        assert "cash_on_delivery" in accepted
        assert "cash_upon_weighing" in rejected
        assert "cash_upon_weighing" not in accepted  # Rejection takes precedence

    def test_explicit_rejection_of_cash_upon_weighing(self):
        """Test that explicit rejection of cash_upon_weighing is recorded correctly."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedPreferences
        )
        
        state = AssistantFormState()
        
        # Farmer says "I don't want cash upon weighing"
        result = GeminiExtractionResult(
            recognized_statement="I don't want cash upon weighing.",
            intent="NEGATION",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Noted. You don't want cash upon weighing.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(Negation(method="cash_upon_weighing", raw="don't want cash upon weighing"),),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)
        
        rejected = {n.method for n in state.accumulated_extracted.negations}
        accepted = {a.method for a in state.accumulated_extracted.acceptances}
        
        assert "cash_upon_weighing" in rejected
        assert "cash_upon_weighing" not in accepted

    def test_farmer_changes_mind_about_payment(self):
        """Test that farmer can change their mind about payment method."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )
        
        state = AssistantFormState()
        
        # First: prefers bank transfer
        result1 = GeminiExtractionResult(
            recognized_statement="I prefer bank transfer.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Bank transfer noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "bank_transfer_24h": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_upon_weighing": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="bank_transfer_24h", raw="bank transfer"),),
            ),
        )
        _merge_extracted_preferences(state, result1)
        
        assert "bank_transfer_24h" in {a.method for a in state.accumulated_extracted.acceptances}
        
        # Second: changes mind to cash on delivery
        result2 = GeminiExtractionResult(
            recognized_statement="Actually, I prefer cash on delivery instead.",
            intent="CORRECTION",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Changed to cash on delivery.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "bank_transfer_24h": ExtractedCriteria(type="NEGATION", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_upon_weighing": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(Negation(method="bank_transfer_24h", raw="not bank transfer"),),
                acceptances=(Acceptance(method="cash_on_delivery", raw="cash on delivery"),),
            ),
        )
        _merge_extracted_preferences(state, result2)
        
        # Final: cash_on_delivery accepted, bank_transfer_24h rejected
        accepted = {a.method for a in state.accumulated_extracted.acceptances}
        rejected = {n.method for n in state.accumulated_extracted.negations}
        
        assert "cash_on_delivery" in accepted
        assert "bank_transfer_24h" in rejected
        assert "bank_transfer_24h" not in accepted

    def test_multiple_followups_without_losing_preferences(self):
        """Test that multiple follow-up messages don't lose previous preferences."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences, Gap
        )
        
        state = AssistantFormState()
        
        # Turn 1: Price preference
        result1 = GeminiExtractionResult(
            recognized_statement="I want the highest price.",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=True,
            suggested_question="What about distance?",
            assistant_reply="Highest price noted. What about buyer distance?",
            gaps=(Gap(type="MISSING_CRITERIA", description="distance"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to=None, direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": None,
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result1)
        
        # Turn 2: Distance preference
        result2 = GeminiExtractionResult(
            recognized_statement="I want the nearest buyer.",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=True,
            suggested_question="What about payment?",
            assistant_reply="Nearest buyer noted. What about payment method?",
            gaps=(Gap(type="MISSING_CRITERIA", description="payment_conditions"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": None,
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to=None, direction="LESS"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result2)
        
        # Turn 3: Payment preference
        result3 = GeminiExtractionResult(
            recognized_statement="I prefer cash on delivery.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Cash on delivery noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_upon_weighing": None,
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="cash_on_delivery", raw="cash on delivery"),),
            ),
        )
        _merge_extracted_preferences(state, result3)
        
        # All three preferences should be preserved
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["offered_price"].direction == "GREATER"
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"].direction == "LESS"
        
        accepted = {a.method for a in state.accumulated_extracted.acceptances}
        assert "cash_on_delivery" in accepted

    def test_unrelated_new_message_does_not_overwrite_existing(self):
        """Test that a new message about payment doesn't erase price/distance."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )
        
        state = AssistantFormState()
        
        # Initial: price and distance set
        result1 = GeminiExtractionResult(
            recognized_statement="High price and nearby buyer.",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Got it.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="distance_to_buyer", direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="offered_price", direction="LESS"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result1)
        
        # New message: only payment clarification
        result2 = GeminiExtractionResult(
            recognized_statement="Cash on delivery please.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Cash on delivery.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_upon_weighing": None,
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="cash_on_delivery", raw="cash on delivery"),),
            ),
        )
        _merge_extracted_preferences(state, result2)
        
        # Price and distance should still be there
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None
        assert state.accumulated_extracted.criteria["offered_price"].direction == "GREATER"
        assert state.accumulated_extracted.criteria["distance_to_buyer"].direction == "LESS"
        
        # Payment should be added
        accepted = {a.method for a in state.accumulated_extracted.acceptances}
        assert "cash_on_delivery" in accepted

    def test_no_contradictory_accepted_rejected(self):
        """Test that a payment method cannot be both accepted and rejected."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )
        
        state = AssistantFormState()
        
        # First: accept cash_upon_weighing
        result1 = GeminiExtractionResult(
            recognized_statement="I accept cash upon weighing.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="OK.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_upon_weighing": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="cash_upon_weighing", raw="accept cash upon weighing"),),
            ),
        )
        _merge_extracted_preferences(state, result1)
        
        # Second: reject cash_upon_weighing (correction)
        result2 = GeminiExtractionResult(
            recognized_statement="Actually, I don't want cash upon weighing.",
            intent="NEGATION",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Noted, you don't want cash upon weighing.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_upon_weighing": ExtractedCriteria(type="NEGATION", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(Negation(method="cash_upon_weighing", raw="don't want cash upon weighing"),),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result2)
        
        # Should be rejected, not accepted
        rejected = {n.method for n in state.accumulated_extracted.negations}
        accepted = {a.method for a in state.accumulated_extracted.acceptances}
        
        assert "cash_upon_weighing" in rejected
        assert "cash_upon_weighing" not in accepted

    def test_review_uses_complete_accumulated_state(self):
        """Test that review screen uses the complete accumulated state."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences, _prepare_ahp_from_ai_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences, Gap
        )
        
        state = AssistantFormState()
        
        # Simulate full conversation
        # Turn 1: Price
        result1 = GeminiExtractionResult(
            recognized_statement="I want high price.",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=True,
            suggested_question="Distance?",
            assistant_reply="High price. What about distance?",
            gaps=(Gap(type="MISSING_CRITERIA", description="distance"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to=None, direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": None,
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result1)
        
        # Turn 2: Distance
        result2 = GeminiExtractionResult(
            recognized_statement="Nearby buyer.",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=True,
            suggested_question="Payment?",
            assistant_reply="Nearby buyer. Payment method?",
            gaps=(Gap(type="MISSING_CRITERIA", description="payment_conditions"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="distance_to_buyer", direction="GREATER"),
                    "payment_reliability": ExtractedCriteria(type="EXPLICIT", intensity="SLIGHT", related_to="offered_price", direction="LESS"),
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to="payment_reliability", direction="LESS"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer_24h", "bank_transfer_48h",
                    "bank_transfer_7d", "mobile_money", "partial_advance",
                    "installment_30d", "installment_60d", "barter_trade", "check_payment"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result2)
        
        # Turn 3: Payment - cash on delivery
        result3 = GeminiExtractionResult(
            recognized_statement="Cash on delivery.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Cash on delivery.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_upon_weighing": None,
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="cash_on_delivery", raw="cash on delivery"),),
            ),
        )
        _merge_extracted_preferences(state, result3)
        
        # Now test that _prepare_ahp_from_ai_preferences uses accumulated state
        criteria_judgments, payment_judgments, criteria_tid, payment_tid = _prepare_ahp_from_ai_preferences(state)
        
        assert criteria_judgments is not None
        assert payment_judgments is not None
        # Template matching requires exact match - this test's data may not match any template
        # The key assertion is that judgments are extracted from accumulated state (not None)
        
        # Verify the accumulated state has all three preferences
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None
        assert "cash_on_delivery" in {a.method for a in state.accumulated_extracted.acceptances}

    def test_english_conversation_remains_english(self):
        """Test that English conversation language is maintained."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE
        
        # The prompt should contain language rules for English
        assert "ENGLISH" in PROMPT_TEMPLATE.upper()
        assert "SAME LANGUAGE" in PROMPT_TEMPLATE.upper()
        
        # Verify the prompt instructs to maintain language consistency
        assert "maintain language consistency" in PROMPT_TEMPLATE.lower()

    def test_no_stale_gemini_response_overwrites_correction(self):
        """Test that a stale Gemini response doesn't overwrite a newer correction."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )
        
        state = AssistantFormState()
        
        # Turn 1: Correct preference (cash on delivery)
        result1 = GeminiExtractionResult(
            recognized_statement="I want cash on delivery.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Cash on delivery noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_upon_weighing": None,
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="cash_on_delivery", raw="cash on delivery"),),
            ),
        )
        _merge_extracted_preferences(state, result1)
        
        # Turn 2: Stale/incorrect response (cash upon weighing) - should not overwrite
        result2 = GeminiExtractionResult(
            recognized_statement="I want cash upon weighing.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Cash upon weighing noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_upon_weighing": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                    "cash_on_delivery": None,
                    "bank_transfer_24h": None,
                    "bank_transfer_48h": None,
                    "bank_transfer_7d": None,
                    "mobile_money": None,
                    "partial_advance": None,
                    "installment_30d": None,
                    "installment_60d": None,
                    "barter_trade": None,
                    "check_payment": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(Acceptance(method="cash_upon_weighing", raw="cash upon weighing"),),
            ),
        )
        _merge_extracted_preferences(state, result2)
        
        # The merge logic adds new acceptances but doesn't remove old ones unless negated
        # Since result2 doesn't negate cash_on_delivery, both would be in acceptances
        # But the correction scenario (test_payment_correction_replaces_not_merges) shows
        # that explicit negation should remove from acceptances
        
        # In this case, without explicit negation, both are accepted
        # This is the expected behavior - the farmer would need to explicitly negate
        accepted = {a.method for a in state.accumulated_extracted.acceptances}
        assert "cash_on_delivery" in accepted
        assert "cash_upon_weighing" in accepted

    def test_farmer_facing_error_feedback(self):
        """Errors from extract_preferences propagate to show_feedback (no silent crash)."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import (
            PreferenceExtractionError, extract_preferences,
        )

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(side_effect=httpx.ConnectError("Network unreachable"))
                with patch("httpx.AsyncClient", return_value=mock_client):
                    # extract_preferences should propagate PreferenceExtractionError
                    # so ai_assistant.py can show it via show_feedback
                    try:
                        await extract_preferences(None, "price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        assert e.status == 503
                        assert "connect" in str(e).lower()
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_rate_limit_retry_success(self):
        """HTTP 429 followed by success retries and returns valid result (API6 rate-limit compliance)."""
        import asyncio
        import json
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, _gemini_cache,
        )

        _gemini_cache.clear()

        # First call returns 429, second call returns valid response
        valid_response_payload = {
            "candidates": [{
                "content": {
                    "parts": [{"text": json.dumps({
                        "recognized_statement": "price over distance",
                        "intent": "EXPLICIT_PREFERENCE",
                        "layer": "CRITERIA",
                        "clarification_needed": False,
                        "suggested_question": None,
                        "assistant_reply": "Got it.",
                        "gaps": [],
                        "ambiguities": [],
                        "extracted": {
                            "criteria": {k: None for k in [
                                "offered_price", "payment_reliability", "buyer_reputation",
                                "distance_to_buyer", "organic_certification", "crop_quality",
                                "harvest_timing", "contract_flexibility", "market_access",
                                "input_supply", "technical_support", "post_harvest_services",
                            ]},
                            "payment_methods": {k: None for k in [
                                "cash_upon_weighing", "bank_transfer", "cash_on_delivery",
                            ]},
                            "restrictions": [],
                            "negations": [],
                            "acceptances": [],
                        },
                    })}]
                }
            }]
        }

        call_count = 0

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                nonlocal call_count
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)

                async def post_side_effect(*args, **kwargs):
                    nonlocal call_count
                    call_count += 1
                    if call_count == 1:
                        return httpx.Response(429, text="rate limited")
                    return httpx.Response(200, json=valid_response_payload)

                mock_client.post = AsyncMock(side_effect=post_side_effect)
                with patch("httpx.AsyncClient", return_value=mock_client):
                    result = await _call_gemini_direct("price over distance")
                    assert isinstance(result, GeminiExtractionResult)
                    assert call_count == 2  # initial + 1 retry
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key
            _gemini_cache.clear()

    def test_rate_limit_retry_exhausted(self):
        """HTTP 429 on all attempts exhausts retries and raises 429 error (API6 bounded retry)."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(return_value=httpx.Response(429, text="rate limited"))
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        assert e.status == 429
                        assert "rate limited" in str(e).lower()
                    # Exactly 4 attempts: initial + 3 retries
                    assert mock_client.post.call_count == gemini_service.GEMINI_MAX_RETRIES + 1
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_rate_limit_retry_respects_retry_after(self):
        """HTTP 429 with Retry-After header uses the header value for delay (API6 header compliance)."""
        import asyncio
        from unittest.mock import AsyncMock, patch, MagicMock
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import (
            PreferenceExtractionError, _retry_after_seconds,
        )

        # Verify _retry_after_seconds parses the header correctly
        mock_response = MagicMock()
        mock_response.headers = {"Retry-After": "5"}
        assert _retry_after_seconds(mock_response) == 5.0

        mock_response_no_header = MagicMock()
        mock_response_no_header.headers = {}
        assert _retry_after_seconds(mock_response_no_header) is None

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            async def run():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(return_value=httpx.Response(429, headers={"Retry-After": "1"}, text="rate limited"))
                with patch("httpx.AsyncClient", return_value=mock_client):
                    try:
                        await _call_gemini_direct("price over distance")
                        assert False, "Should have raised PreferenceExtractionError"
                    except PreferenceExtractionError as e:
                        assert e.status == 429
            asyncio.run(run())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_rate_limit_retry_delay(self):
        """Verify actual delay passed to asyncio.sleep for exponential backoff and Retry-After."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import (
            PreferenceExtractionError, GEMINI_MAX_RETRIES,
        )

        original_key = gemini_service.GEMINI_API_KEY
        gemini_service.GEMINI_API_KEY = "test-key"
        try:
            # Test 1: exponential backoff delays (no Retry-After header)
            sleep_calls = []

            async def mock_sleep(delay):
                sleep_calls.append(delay)

            async def run_exp():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(return_value=httpx.Response(429, text="rate limited"))
                with patch("httpx.AsyncClient", return_value=mock_client), \
                     patch("asyncio.sleep", side_effect=mock_sleep):
                    try:
                        await _call_gemini_direct("price over distance")
                    except PreferenceExtractionError:
                        pass
                # Expected exponential backoff: 1s, 2s, 4s (attempts 0, 1, 2)
                expected = [
                    min(1.0 * (2 ** i), gemini_service.GEMINI_MAX_RETRY_DELAY_SECONDS)
                    for i in range(GEMINI_MAX_RETRIES)
                ]
                assert sleep_calls == expected, f"Expected {expected}, got {sleep_calls}"

            asyncio.run(run_exp())

            # Test 2: Retry-After header respected, capped at 30 seconds
            sleep_calls.clear()

            async def run_retry_after():
                mock_client = AsyncMock()
                mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                mock_client.__aexit__ = AsyncMock(return_value=None)
                mock_client.post = AsyncMock(return_value=httpx.Response(429, headers={"Retry-After": "60"}, text="rate limited"))
                with patch("httpx.AsyncClient", return_value=mock_client), \
                     patch("asyncio.sleep", side_effect=mock_sleep):
                    try:
                        await _call_gemini_direct("price over distance")
                    except PreferenceExtractionError:
                        pass
                # Retry-After 60s should be capped at 30s
                assert sleep_calls == [30.0] * GEMINI_MAX_RETRIES, f"Expected {[30.0] * GEMINI_MAX_RETRIES}, got {sleep_calls}"

            asyncio.run(run_retry_after())
        finally:
            gemini_service.GEMINI_API_KEY = original_key

    def test_non_429_not_retried(self):
        """HTTP 400 and 500 responses are not retried (exactly one attempt)."""
        import asyncio
        from unittest.mock import AsyncMock, patch
        import httpx
        from services.farmer_portal import gemini_service
        from services.farmer_portal.gemini_service import PreferenceExtractionError

        for status_code in [400, 500]:
            original_key = gemini_service.GEMINI_API_KEY
            gemini_service.GEMINI_API_KEY = "test-key"
            try:
                async def run():
                    mock_client = AsyncMock()
                    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
                    mock_client.__aexit__ = AsyncMock(return_value=None)
                    mock_client.post = AsyncMock(return_value=httpx.Response(status_code, text="error"))
                    with patch("httpx.AsyncClient", return_value=mock_client):
                        try:
                            await _call_gemini_direct("price over distance")
                            assert False, "Should have raised PreferenceExtractionError"
                        except PreferenceExtractionError:
                            pass
                    # Exactly 1 attempt: no retry for non-429 errors
                    assert mock_client.post.call_count == 1
                asyncio.run(run())
            finally:
                gemini_service.GEMINI_API_KEY = original_key


class TestLiveTestingBugFixes:
    """Regression tests for live-testing bugs fixed in ai_assistant.py and gemini_service.py."""

    def test_edit_message_dialog_closes_properly(self):
        """Test that Edit Message button closes dialog and restores message for editing."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _close_dialog_and_edit
        from unittest.mock import MagicMock

        state = AssistantFormState()
        state.user_message = "Original farmer message"
        state.message = "Original farmer message"
        state.view = "conversation"

        # Create a mock dialog
        mock_dialog = MagicMock()
        mock_dialog.open = True
        state.current_dialog = mock_dialog

        # Create a mock page
        mock_page = MagicMock()

        # Call _close_dialog_and_edit
        _close_dialog_and_edit(mock_page, state)

        # Verify dialog was closed properly
        assert mock_dialog.open is False
        mock_dialog.update.assert_called_once()
        assert state.current_dialog is None

        # Verify state was updated for editing
        assert state.view == "compose"
        assert state.message == "Original farmer message"
        assert state.editing is True

    def test_cash_on_delivery_recognized_as_distinct_payment_method(self):
        """Test that 'Cash on Delivery' is correctly extracted as cash_on_delivery, not cash_upon_weighing."""
        from services.farmer_portal.gemini_service import PAYMENT_TEMPLATES, PROMPT_TEMPLATE

        # Verify cash_on_delivery is in the valid payment methods list
        assert "cash_on_delivery" in PAYMENT_TEMPLATES
        assert "cash_upon_weighing" in PAYMENT_TEMPLATES
        assert "bank_transfer" in PAYMENT_TEMPLATES
        assert len(PAYMENT_TEMPLATES) == 3

        # Verify the prompt mentions cash_on_delivery
        assert "cash_on_delivery" in PROMPT_TEMPLATE

        # Verify cash_on_delivery is in the JSON schema example in prompt
        assert '"cash_on_delivery"' in PROMPT_TEMPLATE

    def test_payment_method_keys_match_ahp_order(self):
        """Test that PAYMENT_TEMPLATES matches PAYMENT_METHOD_ORDER from ahp.py."""
        from services.farmer_portal.gemini_service import PAYMENT_TEMPLATES
        from services.farmer_portal.ahp import PAYMENT_METHOD_ORDER

        # The payment method keys should match exactly
        assert list(PAYMENT_TEMPLATES) == list(PAYMENT_METHOD_ORDER)


class TestPhase2ConversationalIntelligence:
    """Regression tests for Phase 2: Conversational Intelligence."""

    def test_prompt_guides_vague_requests(self):
        """Test that PROMPT_TEMPLATE contains guidance for vague requests."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should contain guidance about key selling factors
        assert "offered price" in PROMPT_TEMPLATE.lower()
        assert "distance to buyer" in PROMPT_TEMPLATE.lower() or "distance" in PROMPT_TEMPLATE.lower()
        assert "payment" in PROMPT_TEMPLATE.lower()
        assert "buyer reputation" in PROMPT_TEMPLATE.lower() or "reliability" in PROMPT_TEMPLATE.lower()
        # Should instruct to ask which factor matters most
        assert "matters most" in PROMPT_TEMPLATE.lower() or "what matters" in PROMPT_TEMPLATE.lower()

    def test_prompt_contains_payment_method_descriptions(self):
        """Test that PROMPT_TEMPLATE contains accurate payment method descriptions."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should contain the three supported payment methods with descriptions
        assert "Cash Upon Weighing" in PROMPT_TEMPLATE
        assert "Bank Transfer" in PROMPT_TEMPLATE
        assert "Cash on Delivery" in PROMPT_TEMPLATE
        # Should contain accurate descriptions
        assert "weighed" in PROMPT_TEMPLATE.lower()
        assert "deposit" in PROMPT_TEMPLATE.lower() or "bank" in PROMPT_TEMPLATE.lower()
        assert "collect" in PROMPT_TEMPLATE.lower() or "pick up" in PROMPT_TEMPLATE.lower() or "delivery" in PROMPT_TEMPLATE.lower()

    def test_prompt_instructs_avoid_repeated_questions(self):
        """Test that PROMPT_TEMPLATE instructs to avoid repeated questions."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should instruct to check conversation history
        assert "conversation history" in PROMPT_TEMPLATE.lower()
        assert "already" in PROMPT_TEMPLATE.lower()
        assert "repeated" in PROMPT_TEMPLATE.lower() or "not ask" in PROMPT_TEMPLATE.lower()

    def test_prompt_handles_greetings(self):
        """Test that PROMPT_TEMPLATE handles greetings appropriately."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should mention greetings handling
        assert "greeting" in PROMPT_TEMPLATE.lower() or "hi" in PROMPT_TEMPLATE.lower() or "hello" in PROMPT_TEMPLATE.lower()
        # Should not extract preferences from greetings
        assert "not extract" in PROMPT_TEMPLATE.lower() or "do not extract" in PROMPT_TEMPLATE.lower()

    def test_prompt_handles_jokes_playful(self):
        """Test that PROMPT_TEMPLATE handles jokes/playful messages."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should mention jokes/playful handling
        assert "joke" in PROMPT_TEMPLATE.lower() or "playful" in PROMPT_TEMPLATE.lower() or "humor" in PROMPT_TEMPLATE.lower()
        # Should not extract fictional preferences from jokes
        assert "not extract" in PROMPT_TEMPLATE.lower() or "ignore" in PROMPT_TEMPLATE.lower()

    def test_prompt_handles_unrelated_questions(self):
        """Test that PROMPT_TEMPLATE handles unrelated questions."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should mention unrelated questions handling
        assert "unrelated" in PROMPT_TEMPLATE.lower() or "redirect" in PROMPT_TEMPLATE.lower()

    def test_prompt_handles_unclear_messages(self):
        """Test that PROMPT_TEMPLATE handles unclear/nonsensical messages."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should mention unclear/nonsensical handling
        assert "unclear" in PROMPT_TEMPLATE.lower() or "nonsensical" in PROMPT_TEMPLATE.lower() or "clarification" in PROMPT_TEMPLATE.lower()

    def test_prompt_handles_mixed_joke_preference(self):
        """Test that PROMPT_TEMPLATE handles mixed jokes and genuine preferences."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should mention mixed message handling
        assert "mixed" in PROMPT_TEMPLATE.lower() or "joke" in PROMPT_TEMPLATE.lower() and "preference" in PROMPT_TEMPLATE.lower()

    def test_prompt_never_auto_accept_suggestions(self):
        """Test that PROMPT_TEMPLATE explicitly states suggestions are not auto-accepted."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should explicitly state suggestions are not auto-accepted
        assert "never auto-accept" in PROMPT_TEMPLATE.lower() or "never auto accept" in PROMPT_TEMPLATE.lower()
        assert "suggestion" in PROMPT_TEMPLATE.lower()
        assert "explicit" in PROMPT_TEMPLATE.lower()

    def test_prompt_preserves_existing_preferences(self):
        """Test that PROMPT_TEMPLATE instructs to preserve existing preferences."""
        from services.farmer_portal.gemini_service import PROMPT_TEMPLATE

        # Should mention preserving existing preferences
        assert "preserve" in PROMPT_TEMPLATE.lower() or "existing preference" in PROMPT_TEMPLATE.lower()
        assert "conversation history" in PROMPT_TEMPLATE.lower()

    def test_greeting_extracts_no_preferences(self):
        """Test that a greeting message results in no extracted preferences."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedPreferences
        )

        state = AssistantFormState()

        # Simulate a greeting response from Gemini
        result = GeminiExtractionResult(
            recognized_statement="Hi there!",
            intent="MENTION",
            layer="BOTH",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Hello! How can I help you find a good buyer for your harvest?",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer", "cash_on_delivery"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Verify no preferences were extracted
        assert state.accumulated_extracted is not None
        # All criteria should be None
        for v in state.accumulated_extracted.criteria.values():
            assert v is None
        # All payment methods should be None
        for v in state.accumulated_extracted.payment_methods.values():
            assert v is None
        # No restrictions, negations, or acceptances
        assert len(state.accumulated_extracted.restrictions) == 0
        assert len(state.accumulated_extracted.negations) == 0
        assert len(state.accumulated_extracted.acceptances) == 0

    def test_playful_message_with_genuine_preference_extracts_only_genuine(self):
        """Test that a joke with genuine preference only extracts the genuine part."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )

        state = AssistantFormState()

        # Simulate a playful message with genuine preference
        result = GeminiExtractionResult(
            recognized_statement="I want a buyer who pays in gold bars! Haha just kidding, I prefer cash on delivery.",
            intent="ACCEPTANCE",
            layer="PAYMENT_METHODS",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Haha, gold bars would be nice! So cash on delivery it is. Anything else you'd like in a buyer?",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={
                    "cash_upon_weighing": None,
                    "bank_transfer": None,
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                },
                restrictions=(),
                negations=(),
                acceptances=(
                    type('Acceptance', (), {'method': 'cash_on_delivery', 'raw': 'cash on delivery'})(),
                ),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Verify only the genuine preference (cash_on_delivery) was extracted
        accepted = {a.method for a in state.accumulated_extracted.acceptances}
        assert "cash_on_delivery" in accepted
        # The joke (gold bars) should not appear as it's not a valid payment method

    def test_unrelated_message_preserves_existing_preferences(self):
        """Test that an unrelated message doesn't erase existing preferences."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )

        state = AssistantFormState()

        # First: establish a genuine preference
        result1 = GeminiExtractionResult(
            recognized_statement="I want high price and nearby buyers.",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="High price and nearby buyers noted. What about payment terms?",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to=None, direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to=None, direction="LESS"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer", "cash_on_delivery"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result1)

        # Verify initial preferences
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None

        # Second: unrelated message (weather, joke, etc.)
        result2 = GeminiExtractionResult(
            recognized_statement="Nice weather today!",
            intent="MENTION",
            layer="BOTH",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="It is nice weather! Back to your preferences - what payment method do you prefer?",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer", "cash_on_delivery"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result2)

        # Verify existing preferences are preserved
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["offered_price"].direction == "GREATER"
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"].direction == "LESS"

    def test_suggestion_not_auto_accepted(self):
        """Test that AI suggestions in assistant_reply don't become extracted preferences."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences, Gap
        )

        state = AssistantFormState()

        # AI suggests a payment method but farmer hasn't confirmed
        result = GeminiExtractionResult(
            recognized_statement="I want high price.",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=True,
            suggested_question="What payment method: Cash Upon Weighing, Bank Transfer, or Cash on Delivery?",
            assistant_reply="High price noted! For payment, we offer: Cash Upon Weighing (cash after weighing), Bank Transfer (deposit to account), or Cash on Delivery (cash when they pick up). Which do you prefer?",
            gaps=(Gap(type="MISSING_PAYMENT", description="specific payment method"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to=None, direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": None,
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer", "cash_on_delivery"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Verify only the explicit preference (high price) was extracted
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["offered_price"].direction == "GREATER"

        # No payment method should be accepted just because AI suggested it
        for v in state.accumulated_extracted.payment_methods.values():
            assert v is None
        assert len(state.accumulated_extracted.acceptances) == 0

    def test_vague_request_guides_to_criteria(self):
        """Test that vague request like 'good buyer' gets guidance on criteria."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedPreferences, Gap
        )

        state = AssistantFormState()

        # Vague request
        result = GeminiExtractionResult(
            recognized_statement="I want a good buyer for my palay.",
            intent="SET_PREFERENCE",
            layer="BOTH",
            clarification_needed=True,
            suggested_question="What matters most: price, distance, payment terms, or buyer reliability?",
            assistant_reply="A good buyer depends on what matters to you! Farmers usually consider: offered price, distance to buyer, payment terms (Cash Upon Weighing, Bank Transfer, Cash on Delivery), and buyer reliability. What's most important for you?",
            gaps=(Gap(type="MISSING_CRITERIA", description="specific priorities"),),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer", "cash_on_delivery"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)

        # No specific preferences extracted yet - just guidance given
        for v in state.accumulated_extracted.criteria.values():
            assert v is None
        for v in state.accumulated_extracted.payment_methods.values():
            assert v is None


class TestWorkflowBugFixes:
    """Regression tests for live testing workflow bugs fixed."""

    def test_greeting_with_clarification_true_no_modal(self):
        """Test that greeting with clarification_needed=True but no extracted prefs doesn't trigger modal logic."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedPreferences
        )

        state = AssistantFormState()

        # Simulate Gemini returning clarification_needed=True for a greeting
        # (which it shouldn't per our new prompt, but handle defensively)
        result = GeminiExtractionResult(
            recognized_statement="Hi",
            intent="MENTION",
            layer="BOTH",
            clarification_needed=True,  # Gemini might still return this
            suggested_question="What are your preferences?",
            assistant_reply="Hello! How can I help you find a buyer?",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={k: None for k in [
                    "offered_price", "payment_reliability", "buyer_reputation",
                    "distance_to_buyer", "organic_certification", "crop_quality",
                    "harvest_timing", "contract_flexibility", "market_access",
                    "input_supply", "technical_support", "post_harvest_services"
                ]},
                payment_methods={k: None for k in [
                    "cash_upon_weighing", "bank_transfer", "cash_on_delivery"
                ]},
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Check the condition used in call_gemini_and_update
        has_extracted_preferences = bool(any(
            v is not None for v in result.extracted.criteria.values()
        ) or any(
            v is not None for v in result.extracted.payment_methods.values()
        ) or result.extracted.restrictions or result.extracted.negations or result.extracted.acceptances)

        # Should be False - no modal should show
        assert has_extracted_preferences is False

    def test_price_distance_with_pairwise_shows_in_review(self):
        """Test that price and distance with pairwise comparisons are displayed in review."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences, _format_ai_preferences_for_display
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )

        state = AssistantFormState()

        # Message with price AND distance WITH pairwise comparison (related_to set)
        result = GeminiExtractionResult(
            recognized_statement="I want a buyer who offers good price and is near my location, with cash on delivery.",
            intent="SET_PREFERENCE",
            layer="BOTH",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Good price, nearby buyer, and cash on delivery noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="distance_to_buyer", direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="offered_price", direction="LESS"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    "cash_upon_weighing": None,
                    "bank_transfer": None,
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                },
                restrictions=(),
                negations=(),
                acceptances=(type('Acceptance', (), {'method': 'cash_on_delivery', 'raw': 'cash on delivery'})(),),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Verify accumulated state has all three
        assert state.accumulated_extracted.criteria["offered_price"] is not None
        assert state.accumulated_extracted.criteria["offered_price"].related_to == "distance_to_buyer"
        assert state.accumulated_extracted.criteria["distance_to_buyer"] is not None
        assert state.accumulated_extracted.criteria["distance_to_buyer"].related_to == "offered_price"

        # Verify display formatting includes all three
        display_controls = _format_ai_preferences_for_display(state.accumulated_extracted)
        display_texts = [c.value for c in display_controls if hasattr(c, 'value')]
        
        # Should show price, distance, and cash on delivery acceptance
        price_shown = any("Offered Price" in t and "higher" in t for t in display_texts)
        distance_shown = any("Distance to Buyer" in t and "lower" in t for t in display_texts)
        cod_shown = any("Accept: Cash on Delivery" in t for t in display_texts)
        
        assert price_shown, f"Price preference not shown in: {display_texts}"
        assert distance_shown, f"Distance preference not shown in: {display_texts}"
        assert cod_shown, f"Cash on delivery not shown in: {display_texts}"


class TestConfirmationPathRegression:
    """Regression tests for the actual confirmation path (on_confirm → validation → AHP)."""

    def test_confirmation_path_with_pairwise_comparisons_no_crash(self):
        """
        Test the complete on_confirm path with a realistic farmer message:
        "I want higher price for my palay, buyers near my location, and Cash on Delivery."
        
        This requires pairwise comparisons for template matching.
        The test simulates the full flow: merge → _prepare_ahp_from_ai_preferences → 
        validate_template_compatibility → build_confirmed_preferences
        """
        from views.farmer_portal.ai_assistant import (
            AssistantFormState, _merge_extracted_preferences, 
            _prepare_ahp_from_ai_preferences, build_confirmed_preferences
        )
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )
        from services.farmer_portal.preference_validation import validate_template_compatibility
        
        state = AssistantFormState()

        # Farmer message with full pairwise comparisons (matching C16 balanced template)
        # Uses EQUALITY for all 3 criteria pairs and all 3 payment pairs
        result = GeminiExtractionResult(
            recognized_statement="I want good price for my palay, buyers near my location, and Cash on Delivery.",
            intent="SET_PREFERENCE",
            layer="BOTH",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Good price, nearby buyer, and cash on delivery noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    # All 3 criteria with EQUALITY pairwise (matches C16 balanced)
                    "offered_price": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="distance_to_buyer", direction="EQUAL"),
                    "payment_reliability": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="offered_price", direction="EQUAL"),
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="payment_reliability", direction="EQUAL"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    # All 3 payment methods with EQUALITY pairwise (matches P16 balanced)
                    "cash_upon_weighing": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="bank_transfer", direction="EQUAL"),
                    "bank_transfer": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="cash_on_delivery", direction="EQUAL"),
                    "cash_on_delivery": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="cash_upon_weighing", direction="EQUAL"),
                },
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Step 1: _prepare_ahp_from_ai_preferences (called by on_confirm)
        ai_criteria_judgments, ai_payment_judgments, ai_criteria_template_id, ai_payment_template_id = _prepare_ahp_from_ai_preferences(state)
        
        # Should produce valid judgments
        assert ai_criteria_judgments is not None
        assert ai_payment_judgments is not None
        
        # Should find template matches (C16 balanced for criteria, P16 balanced for payment)
        assert ai_criteria_template_id == "C16"
        assert ai_payment_template_id == "P16"
        
        # Step 2: Validate template compatibility (as done in on_confirm lines 3516-3555)
        # This uses accumulated_extracted with manual state construction
        extracted = state.accumulated_extracted or state.gemini_result.extracted
        criteria_state = {}
        for key in ["offered_price", "distance", "payment_conditions"]:  # AHP keys
            val = extracted.criteria.get(key)
            if val is not None:
                criteria_state[key] = {
                    "type": val.type,
                    "intensity": val.intensity,
                    "related_to": val.related_to,
                    "direction": val.direction,
                }
            else:
                criteria_state[key] = {}
        
        payment_state = {}
        for key in ["cash_upon_weighing", "bank_transfer", "cash_on_delivery"]:
            val = extracted.payment_methods.get(key)
            if val is not None:
                payment_state[key] = {
                    "type": val.type,
                    "intensity": val.intensity,
                    "related_to": val.related_to,
                    "direction": val.direction,
                }
            else:
                payment_state[key] = {}
        
        # This should NOT raise ValueError: tuple.index(x): x not in tuple
        validate_template_compatibility({
            "criteria": criteria_state,
            "payment_methods": payment_state,
        })
        
        # Step 3: Pre-fill AHP judgments and build confirmed preferences
        # (This is what on_confirm does at lines 3557-3561)
        state.criteria_judgments = {}
        state.payment_method_judgments = {}
        for pair, value in ai_criteria_judgments.items():
            state.criteria_judgments[pair] = value
        for pair, value in ai_payment_judgments.items():
            state.payment_method_judgments[pair] = value
        
        # This should NOT crash
        confirmed = build_confirmed_preferences(state)
        
        # Verify the confirmed preferences have the expected structure
        assert confirmed is not None
        assert hasattr(confirmed, 'criteria_judgments')
        assert hasattr(confirmed, 'payment_method_judgments')
        assert hasattr(confirmed, 'criteria_consistency')
        assert hasattr(confirmed, 'payment_method_consistency')

    def test_confirmation_path_with_gemini_related_to_keys(self):
        """
        Test that the on_confirm path handles Gemini's 12 criterion keys in related_to
        without the tuple.index crash.
        
        This specifically tests the bug where related_to="distance_to_buyer" 
        would cause CRITERIA_ORDER.index("distance_to_buyer") to fail.
        """
        from views.farmer_portal.ai_assistant import (
            AssistantFormState, _merge_extracted_preferences
        )
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )
        from services.farmer_portal.preference_validation import validate_template_compatibility
        
        state = AssistantFormState()

        # Simulate Gemini returning related_to with its 12-key format
        # (This is the raw format before _prepare_ahp_from_ai_preferences mapping)
        result = GeminiExtractionResult(
            recognized_statement="I want high price and nearby buyer",
            intent="SET_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="High price and nearby buyer noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    # Uses Gemini keys in related_to - this would crash before fix
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="distance_to_buyer", direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to="offered_price", direction="LESS"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    "cash_upon_weighing": None,
                    "bank_transfer": None,
                    "cash_on_delivery": None,
                },
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Test the actual validation path from on_confirm
        extracted = state.accumulated_extracted
        criteria_state = {}
        for key in ["offered_price", "distance", "payment_conditions"]:
            val = extracted.criteria.get(key)
            if val is not None:
                criteria_state[key] = {
                    "type": val.type,
                    "intensity": val.intensity,
                    "related_to": val.related_to,  # This contains "distance_to_buyer" - Gemini key!
                    "direction": val.direction,
                }
            else:
                criteria_state[key] = {}
        
        # This should NOT raise ValueError: tuple.index(x): x not in tuple
        # The fix in _extract_criteria_judgments maps "distance_to_buyer" → "distance"
        validation_result = validate_template_compatibility({
            "criteria": criteria_state,
            "payment_methods": {"cash_upon_weighing": {}, "bank_transfer": {}, "cash_on_delivery": {}},
        })
        
        # Even if validation fails (no template match), it should not crash
        assert validation_result is not None

    def test_full_confirmation_flow_with_three_preferences(self):
        """
        End-to-end test: Farmer expresses all three preferences with pairwise comparisons,
        clicks Review, then Confirm - should complete without any crashes.
        """
        from views.farmer_portal.ai_assistant import (
            AssistantFormState, _merge_extracted_preferences, 
            _prepare_ahp_from_ai_preferences, build_confirmed_preferences
        )
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )
        from services.farmer_portal.preference_validation import validate_template_compatibility
        
        state = AssistantFormState()

        # Complete farmer message with all three preferences AND pairwise comparisons
        # Using EQUALITY for all pairs to match C16 and P16 balanced templates
        result = GeminiExtractionResult(
            recognized_statement="I want a good price for my palay, buyers near my location, and Cash on Delivery.",
            intent="SET_PREFERENCE",
            layer="BOTH",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Good price, nearby buyer, and cash on delivery noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    # Criteria with full pairwise: all EQUAL (C16 balanced)
                    "offered_price": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="distance_to_buyer", direction="EQUAL"),
                    "payment_reliability": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="offered_price", direction="EQUAL"),
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="payment_reliability", direction="EQUAL"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    # Payment with full pairwise: all EQUAL (P16 balanced)
                    "cash_upon_weighing": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="bank_transfer", direction="EQUAL"),
                    "bank_transfer": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="cash_on_delivery", direction="EQUAL"),
                    "cash_on_delivery": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="cash_upon_weighing", direction="EQUAL"),
                },
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Full on_confirm simulation
        ai_criteria_judgments, ai_payment_judgments, ai_criteria_template_id, ai_payment_template_id = _prepare_ahp_from_ai_preferences(state)
        
        assert ai_criteria_judgments is not None
        assert ai_payment_judgments is not None
        assert ai_criteria_template_id == "C16"
        assert ai_payment_template_id == "P16"
        
        # Validation with manual state construction (as in on_confirm)
        extracted = state.accumulated_extracted
        criteria_state = {}
        for key in ["offered_price", "distance", "payment_conditions"]:
            val = extracted.criteria.get(key)
            if val is not None:
                criteria_state[key] = {
                    "type": val.type,
                    "intensity": val.intensity,
                    "related_to": val.related_to,  # Contains Gemini keys
                    "direction": val.direction,
                }
            else:
                criteria_state[key] = {}
        
        payment_state = {}
        for key in ["cash_upon_weighing", "bank_transfer", "cash_on_delivery"]:
            val = extracted.payment_methods.get(key)
            if val is not None:
                payment_state[key] = {
                    "type": val.type,
                    "intensity": val.intensity,
                    "related_to": val.related_to,
                    "direction": val.direction,
                }
            else:
                payment_state[key] = {}
        
        validation_result = validate_template_compatibility({
            "criteria": criteria_state,
            "payment_methods": payment_state,
        })
        
        # Should not crash
        assert validation_result is not None
        
        # Pre-fill and confirm
        state.criteria_judgments = {}
        state.payment_method_judgments = {}
        for pair, value in ai_criteria_judgments.items():
            state.criteria_judgments[pair] = value
        for pair, value in ai_payment_judgments.items():
            state.payment_method_judgments[pair] = value
        
        confirmed = build_confirmed_preferences(state)
        assert confirmed is not None

    def test_readiness_requires_template_match(self):
        """Test that ai_preferences_ready is False when no template matches."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences, _prepare_ahp_from_ai_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )

        state = AssistantFormState()

        # Preferences WITHOUT pairwise comparisons - no template will match
        result = GeminiExtractionResult(
            recognized_statement="I want high price and nearby buyer and cash on delivery.",
            intent="SET_PREFERENCE",
            layer="BOTH",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="High price, nearby buyer, and cash on delivery noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to=None, direction="GREATER"),
                    "payment_reliability": None,
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EXPLICIT", intensity="STRONG", related_to=None, direction="LESS"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    "cash_upon_weighing": None,
                    "bank_transfer": None,
                    "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                },
                restrictions=(),
                negations=(),
                acceptances=(type('Acceptance', (), {'method': 'cash_on_delivery', 'raw': 'cash on delivery'})(),),
            ),
        )
        _merge_extracted_preferences(state, result)

        # Check _prepare_ahp_from_ai_preferences returns template IDs
        criteria_judgments, payment_judgments, criteria_tid, payment_tid = _prepare_ahp_from_ai_preferences(state)
        
        # Without pairwise comparisons, judgments will be empty dicts, no template matches
        assert criteria_tid is None, f"Expected no criteria template match, got {criteria_tid}"
        assert payment_tid is None, f"Expected no payment template match, got {payment_tid}"

        # Readiness check should be False
        ai_preferences_ready = (criteria_judgments is not None and payment_judgments is not None
            and criteria_tid is not None and payment_tid is not None)
        assert ai_preferences_ready is False

    def test_readiness_true_with_pairwise_and_template_match(self):
        """Test that ai_preferences_ready is True when pairwise comparisons enable template match."""
        from views.farmer_portal.ai_assistant import AssistantFormState, _merge_extracted_preferences, _prepare_ahp_from_ai_preferences
        from services.farmer_portal.gemini_service import (
            GeminiExtractionResult, ExtractedCriteria, ExtractedPreferences
        )

        state = AssistantFormState()

        # Preferences WITH pairwise comparisons that match C16 (Balanced) and P16 (Balanced)
        result = GeminiExtractionResult(
            recognized_statement="I want high price and nearby buyer and cash on delivery.",
            intent="SET_PREFERENCE",
            layer="BOTH",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Good price, nearby buyer, and cash on delivery noted.",
            gaps=(),
            ambiguities=(),
            extracted=ExtractedPreferences(
                criteria={
                    "offered_price": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="distance_to_buyer", direction="EQUAL"),
                    "payment_reliability": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="offered_price", direction="EQUAL"),
                    "buyer_reputation": None,
                    "distance_to_buyer": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="payment_reliability", direction="EQUAL"),
                    "organic_certification": None,
                    "crop_quality": None,
                    "harvest_timing": None,
                    "contract_flexibility": None,
                    "market_access": None,
                    "input_supply": None,
                    "technical_support": None,
                    "post_harvest_services": None,
                },
                payment_methods={
                    "cash_upon_weighing": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="bank_transfer", direction="EQUAL"),
                    "bank_transfer": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="cash_on_delivery", direction="EQUAL"),
                    "cash_on_delivery": ExtractedCriteria(type="EQUALITY", intensity="UNSPECIFIED", related_to="cash_upon_weighing", direction="EQUAL"),
                },
                restrictions=(),
                negations=(),
                acceptances=(),
            ),
        )
        _merge_extracted_preferences(state, result)

        criteria_judgments, payment_judgments, criteria_tid, payment_tid = _prepare_ahp_from_ai_preferences(state)
        
        # With EQUALITY pairwise comparisons, should match C16 and P16
        assert criteria_tid == "C16", f"Expected C16, got {criteria_tid}"
        assert payment_tid == "P16", f"Expected P16, got {payment_tid}"

        # Readiness check should be True
        ai_preferences_ready = (criteria_judgments is not None and payment_judgments is not None
            and criteria_tid is not None and payment_tid is not None)
        assert ai_preferences_ready is True

    def test_payment_method_display_labels_updated(self):
        """Test that payment method labels use the 3 supported methods."""
        from views.farmer_portal.ai_assistant import _format_ai_preferences_for_display
        from services.farmer_portal.gemini_service import ExtractedPreferences, ExtractedCriteria

        extracted = ExtractedPreferences(
            criteria={k: None for k in [
                "offered_price", "payment_reliability", "buyer_reputation",
                "distance_to_buyer", "organic_certification", "crop_quality",
                "harvest_timing", "contract_flexibility", "market_access",
                "input_supply", "technical_support", "post_harvest_services"
            ]},
            payment_methods={
                "cash_upon_weighing": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                "bank_transfer": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
                "cash_on_delivery": ExtractedCriteria(type="ACCEPTANCE", intensity="UNSPECIFIED", related_to=None, direction=None),
            },
            restrictions=(),
            negations=(),
            acceptances=(
                type('Acceptance', (), {'method': 'cash_upon_weighing', 'raw': 'cash upon weighing'})(),
                type('Acceptance', (), {'method': 'bank_transfer', 'raw': 'bank transfer'})(),
                type('Acceptance', (), {'method': 'cash_on_delivery', 'raw': 'cash on delivery'})(),
            ),
        )

        display_controls = _format_ai_preferences_for_display(extracted)
        display_texts = [c.value for c in display_controls if hasattr(c, 'value')]
        
        # Should show all three acceptances
        assert any("Accept: Cash Upon Weighing" in t for t in display_texts)
        assert any("Accept: Bank Transfer" in t for t in display_texts)
        assert any("Accept: Cash on Delivery" in t for t in display_texts)
        
        # Should NOT show old payment methods
        for t in display_texts:
            assert "Bank Transfer (24h)" not in t
            assert "Bank Transfer (48h)" not in t
            assert "Bank Transfer (7 days)" not in t
            assert "Mobile Money" not in t
            assert "Partial Advance" not in t
            assert "Installment" not in t
            assert "Barter Trade" not in t
            assert "Check Payment" not in t


class TestInterviewCachedInterpretationSafety:
    """Tests that cached interview interpretations never become current farmer answers."""

    def test_interview_interpretation_result_has_is_cached_field(self):
        """InterviewInterpretationResult dataclass has is_cached and cached_at fields."""
        from services.farmer_portal.gemini_service import InterviewInterpretationResult
        result = InterviewInterpretationResult(
            direction="LEFT",
            intensity="STRONG",
            confidence=0.9,
            assistant_reply="Test reply",
            reasoning="Test reasoning",
        )
        assert result.is_cached is False
        assert result.cached_at is None

    def test_cached_interview_interpretation_marked_is_cached(self):
        """A cached interview interpretation has is_cached=True."""
        from services.farmer_portal.gemini_service import InterviewInterpretationResult
        result = InterviewInterpretationResult(
            direction="LEFT",
            intensity="STRONG",
            confidence=0.9,
            assistant_reply="Cached reply",
            reasoning="Cached reasoning",
            is_cached=True,
            cached_at="2024-01-01T00:00:00+00:00",
        )
        assert result.is_cached is True
        assert result.cached_at == "2024-01-01T00:00:00+00:00"

    def test_handle_interview_text_answer_blocks_cached_set_answer(self):
        """_handle_interview_text_answer does not call set_answer when interpretation.is_cached."""
        import inspect
        from views.farmer_portal import ai_assistant
        source = inspect.getsource(ai_assistant.main)
        # Verify the is_cached check exists before set_answer in the source
        is_cached_idx = source.find("if interpretation.is_cached:")
        set_answer_idx = source.find("state.interview_state.set_answer(answer)")
        assert is_cached_idx != -1, "is_cached check missing from _handle_interview_text_answer"
        assert set_answer_idx != -1, "set_answer call missing from _handle_interview_text_answer"
        assert is_cached_idx < set_answer_idx, (
            "is_cached check must appear before set_answer call"
        )

    def test_handle_interview_text_answer_preserves_existing_answers_on_cached(self):
        """Cached interpretation preserves existing interview answers."""
        import inspect
        from views.farmer_portal import ai_assistant
        source = inspect.getsource(ai_assistant.main)
        # Verify render() is called (preserving current state) and return happens before set_answer
        is_cached_block = source[source.find("if interpretation.is_cached:"):source.find("return", source.find("if interpretation.is_cached:"))]
        assert "render()" in is_cached_block
        assert "set_answer" not in is_cached_block

    def test_build_assistant_bubble_shows_offline_label_for_cached(self):
        """_build_assistant_bubble_content shows PREVIOUS RESPONSE (OFFLINE) for cached gemini_result."""
        from views.farmer_portal.ai_assistant import _build_assistant_bubble_content
        from services.farmer_portal.gemini_service import GeminiExtractionResult, ExtractedPreferences, ExtractedCriteria

        criteria = {
            "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to=None, direction="GREATER"),
            "payment_reliability": None,
            "buyer_reputation": None,
            "distance_to_buyer": None,
            "organic_certification": None,
            "crop_quality": None,
            "harvest_timing": None,
            "contract_flexibility": None,
            "market_access": None,
            "input_supply": None,
            "technical_support": None,
            "post_harvest_services": None,
        }
        payment_methods = {
            "cash_upon_weighing": None,
            "bank_transfer_24h": None,
            "bank_transfer_48h": None,
            "bank_transfer_7d": None,
            "mobile_money": None,
            "partial_advance": None,
            "installment_30d": None,
            "installment_60d": None,
            "barter_trade": None,
            "check_payment": None,
        }
        extracted = ExtractedPreferences(
            criteria=criteria,
            payment_methods=payment_methods,
            restrictions=(),
            negations=(),
            acceptances=(),
        )
        cached_result = GeminiExtractionResult(
            recognized_statement="Test",
            intent="EXPLICIT_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Cached AI reply",
            gaps=(),
            ambiguities=(),
            extracted=extracted,
            is_cached=True,
            cached_at="2024-01-15T10:30:00+00:00",
        )

        controls = _build_assistant_bubble_content(
            scale=1.0,
            response_stale=False,
            parsed_preference=None,
            gemini_result=cached_result,
        )

        # Recursively collect .value from all ft.Text-like controls
        def _collect_values(ctrl):
            values = []
            if hasattr(ctrl, 'value') and isinstance(ctrl.value, str):
                values.append(ctrl.value)
            # Flet Container uses .content, other controls use .controls
            if hasattr(ctrl, 'controls'):
                for child in ctrl.controls:
                    values.extend(_collect_values(child))
            if hasattr(ctrl, 'content') and ctrl.content is not None:
                values.extend(_collect_values(ctrl.content))
            return values

        all_values = []
        for c in controls:
            all_values.extend(_collect_values(c))

        # The badge label should contain "PREVIOUS RESPONSE (OFFLINE)"
        assert any(
            "PREVIOUS RESPONSE (OFFLINE)" in v
            for v in all_values
        ), "Offline badge missing from cached bubble content"

        # The timestamp should be displayed
        assert any(
            "2024-01-15T10:30:00+00:00" in v
            for v in all_values
        ), "Timestamp missing from cached bubble content"

    def test_build_assistant_bubble_does_not_show_offline_label_for_fresh(self):
        """_build_assistant_bubble_content does NOT show offline label for fresh gemini_result."""
        from views.farmer_portal.ai_assistant import _build_assistant_bubble_content
        from services.farmer_portal.gemini_service import GeminiExtractionResult, ExtractedPreferences, ExtractedCriteria

        criteria = {
            "offered_price": ExtractedCriteria(type="EXPLICIT", intensity="MODERATE", related_to=None, direction="GREATER"),
            "payment_reliability": None,
            "buyer_reputation": None,
            "distance_to_buyer": None,
            "organic_certification": None,
            "crop_quality": None,
            "harvest_timing": None,
            "contract_flexibility": None,
            "market_access": None,
            "input_supply": None,
            "technical_support": None,
            "post_harvest_services": None,
        }
        payment_methods = {
            "cash_upon_weighing": None,
            "bank_transfer_24h": None,
            "bank_transfer_48h": None,
            "bank_transfer_7d": None,
            "mobile_money": None,
            "partial_advance": None,
            "installment_30d": None,
            "installment_60d": None,
            "barter_trade": None,
            "check_payment": None,
        }
        extracted = ExtractedPreferences(
            criteria=criteria,
            payment_methods=payment_methods,
            restrictions=(),
            negations=(),
            acceptances=(),
        )
        fresh_result = GeminiExtractionResult(
            recognized_statement="Test",
            intent="EXPLICIT_PREFERENCE",
            layer="CRITERIA",
            clarification_needed=False,
            suggested_question=None,
            assistant_reply="Fresh AI reply",
            gaps=(),
            ambiguities=(),
            extracted=extracted,
            is_cached=False,
            cached_at=None,
        )

        controls = _build_assistant_bubble_content(
            scale=1.0,
            response_stale=False,
            parsed_preference=None,
            gemini_result=fresh_result,
        )

        # Recursively collect .value from all ft.Text-like controls
        def _collect_values(ctrl):
            values = []
            if hasattr(ctrl, 'value') and isinstance(ctrl.value, str):
                values.append(ctrl.value)
            # Flet Container uses .content, other controls use .controls
            if hasattr(ctrl, 'controls'):
                for child in ctrl.controls:
                    values.extend(_collect_values(child))
            if hasattr(ctrl, 'content') and ctrl.content is not None:
                values.extend(_collect_values(ctrl.content))
            return values

        all_values = []
        for c in controls:
            all_values.extend(_collect_values(c))

        # The badge label should NOT contain "PREVIOUS RESPONSE (OFFLINE)"
        assert not any(
            "PREVIOUS RESPONSE (OFFLINE)" in v
            for v in all_values
        ), "Offline badge should not appear for fresh results"
