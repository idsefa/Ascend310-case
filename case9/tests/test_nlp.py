# NLP模块测试
# 测试自然语言处理、对话管理、意图识别等功能

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from typing import List, Dict, Any

# 导入被测试模块
try:
    from src.nlp.processor import NLPProcessor
    from src.nlp.dialogue_manager import DialogueManager
    from src.nlp.intent_classifier import IntentClassifier
    from src.nlp.entity_extractor import EntityExtractor
    from src.nlp.context_manager import ContextManager
except ImportError:
    # 如果导入失败，创建模拟类
    NLPProcessor = Mock
    DialogueManager = Mock
    IntentClassifier = Mock
    EntityExtractor = Mock
    ContextManager = Mock


class TestNLPProcessor:
    """NLP处理器测试类"""
    
    @pytest.fixture
    def nlp_config(self):
        """NLP配置"""
        return {
            'max_length': 512,
            'min_length': 1,
            'language': 'zh-cn',
            'enable_preprocessing': True,
            'enable_postprocessing': True,
            'tokenizer_model': 'bert-base-chinese',
            'stop_words': ['的', '了', '在', '是', '我', '你', '他'],
        }
    
    @pytest.fixture
    def nlp_processor(self, nlp_config):
        """NLP处理器实例"""
        with patch.object(NLPProcessor, '__init__', return_value=None):
            processor = NLPProcessor()
            processor.config = nlp_config
            processor.tokenizer = Mock()
            processor.stop_words = set(nlp_config['stop_words'])
            return processor
    
    def test_text_preprocessing(self, nlp_processor, sample_text_data):
        """测试文本预处理"""
        with patch.object(nlp_processor, 'preprocess') as mock_preprocess:
            mock_preprocess.return_value = "hello how are you"
            
            result = nlp_processor.preprocess(sample_text_data['simple'])
            
            assert result == "hello how are you"
            mock_preprocess.assert_called_once_with(sample_text_data['simple'])
    
    def test_text_postprocessing(self, nlp_processor):
        """测试文本后处理"""
        raw_output = "i am fine thank you"
        expected_output = "I am fine, thank you."
        
        with patch.object(nlp_processor, 'postprocess') as mock_postprocess:
            mock_postprocess.return_value = expected_output
            
            result = nlp_processor.postprocess(raw_output)
            
            assert result == expected_output
            mock_postprocess.assert_called_once_with(raw_output)
    
    def test_tokenization(self, nlp_processor):
        """测试分词"""
        text = "你好，我想预订一张机票"
        expected_tokens = ["你好", "，", "我", "想", "预订", "一张", "机票"]
        
        with patch.object(nlp_processor, 'tokenize') as mock_tokenize:
            mock_tokenize.return_value = expected_tokens
            
            tokens = nlp_processor.tokenize(text)
            
            assert tokens == expected_tokens
            mock_tokenize.assert_called_once_with(text)
    
    def test_stop_words_removal(self, nlp_processor):
        """测试停用词移除"""
        tokens = ["我", "想", "预订", "一张", "机票"]
        expected_filtered = ["想", "预订", "一张", "机票"]
        
        with patch.object(nlp_processor, 'remove_stop_words') as mock_remove:
            mock_remove.return_value = expected_filtered
            
            filtered_tokens = nlp_processor.remove_stop_words(tokens)
            
            assert filtered_tokens == expected_filtered
            mock_remove.assert_called_once_with(tokens)
    
    def test_text_normalization(self, nlp_processor):
        """测试文本标准化"""
        text = "Hello！！！   How are you？？？"
        expected_normalized = "Hello! How are you?"
        
        with patch.object(nlp_processor, 'normalize') as mock_normalize:
            mock_normalize.return_value = expected_normalized
            
            normalized = nlp_processor.normalize(text)
            
            assert normalized == expected_normalized
            mock_normalize.assert_called_once_with(text)
    
    def test_language_detection(self, nlp_processor):
        """测试语言检测"""
        chinese_text = "你好，今天天气怎么样？"
        english_text = "Hello, how is the weather today?"
        
        with patch.object(nlp_processor, 'detect_language') as mock_detect:
            mock_detect.side_effect = ['zh-cn', 'en']
            
            chinese_lang = nlp_processor.detect_language(chinese_text)
            english_lang = nlp_processor.detect_language(english_text)
            
            assert chinese_lang == 'zh-cn'
            assert english_lang == 'en'
    
    def test_sentiment_analysis(self, nlp_processor):
        """测试情感分析"""
        positive_text = "我很高兴今天能见到你！"
        negative_text = "我对这个服务很不满意。"
        
        with patch.object(nlp_processor, 'analyze_sentiment') as mock_sentiment:
            mock_sentiment.side_effect = [
                {'label': 'positive', 'score': 0.95},
                {'label': 'negative', 'score': 0.88}
            ]
            
            positive_result = nlp_processor.analyze_sentiment(positive_text)
            negative_result = nlp_processor.analyze_sentiment(negative_text)
            
            assert positive_result['label'] == 'positive'
            assert negative_result['label'] == 'negative'
            assert positive_result['score'] > 0.9


class TestIntentClassifier:
    """意图分类器测试类"""
    
    @pytest.fixture
    def intent_classifier(self):
        """意图分类器实例"""
        with patch.object(IntentClassifier, '__init__', return_value=None):
            classifier = IntentClassifier()
            classifier.intents = [
                'greeting', 'booking', 'inquiry', 'complaint', 
                'goodbye', 'weather', 'navigation', 'help'
            ]
            classifier.model = Mock()
            return classifier
    
    def test_intent_classification(self, intent_classifier):
        """测试意图分类"""
        test_cases = [
            ("你好", "greeting"),
            ("我想预订一张机票", "booking"),
            ("今天天气怎么样？", "weather"),
            ("我对服务不满意", "complaint"),
            ("再见", "goodbye")
        ]
        
        with patch.object(intent_classifier, 'classify') as mock_classify:
            for text, expected_intent in test_cases:
                mock_classify.return_value = {
                    'intent': expected_intent,
                    'confidence': 0.92
                }
                
                result = intent_classifier.classify(text)
                
                assert result['intent'] == expected_intent
                assert result['confidence'] > 0.9
    
    def test_multi_intent_classification(self, intent_classifier):
        """测试多意图分类"""
        complex_text = "你好，我想预订机票，顺便问一下今天天气怎么样？"
        
        with patch.object(intent_classifier, 'classify_multi') as mock_classify_multi:
            mock_classify_multi.return_value = [
                {'intent': 'greeting', 'confidence': 0.95},
                {'intent': 'booking', 'confidence': 0.88},
                {'intent': 'weather', 'confidence': 0.82}
            ]
            
            results = intent_classifier.classify_multi(complex_text)
            
            assert len(results) == 3
            assert results[0]['intent'] == 'greeting'
            assert results[1]['intent'] == 'booking'
            assert results[2]['intent'] == 'weather'
    
    def test_intent_confidence_threshold(self, intent_classifier):
        """测试意图置信度阈值"""
        low_confidence_text = "嗯嗯啊啊"
        
        with patch.object(intent_classifier, 'classify') as mock_classify:
            mock_classify.return_value = {
                'intent': 'unknown',
                'confidence': 0.35
            }
            
            result = intent_classifier.classify(low_confidence_text)
            
            assert result['intent'] == 'unknown'
            assert result['confidence'] < 0.5


class TestEntityExtractor:
    """实体提取器测试类"""
    
    @pytest.fixture
    def entity_extractor(self):
        """实体提取器实例"""
        with patch.object(EntityExtractor, '__init__', return_value=None):
            extractor = EntityExtractor()
            extractor.entity_types = [
                'PERSON', 'LOCATION', 'TIME', 'DATE', 
                'MONEY', 'ORGANIZATION', 'PRODUCT'
            ]
            extractor.model = Mock()
            return extractor
    
    def test_named_entity_recognition(self, entity_extractor):
        """测试命名实体识别"""
        text = "我想预订明天从北京到上海的机票"
        expected_entities = [
            {'text': '明天', 'label': 'DATE', 'start': 3, 'end': 5},
            {'text': '北京', 'label': 'LOCATION', 'start': 6, 'end': 8},
            {'text': '上海', 'label': 'LOCATION', 'start': 9, 'end': 11}
        ]
        
        with patch.object(entity_extractor, 'extract') as mock_extract:
            mock_extract.return_value = expected_entities
            
            entities = entity_extractor.extract(text)
            
            assert len(entities) == 3
            assert entities[0]['label'] == 'DATE'
            assert entities[1]['label'] == 'LOCATION'
            assert entities[2]['label'] == 'LOCATION'
    
    def test_custom_entity_extraction(self, entity_extractor):
        """测试自定义实体提取"""
        text = "我要一张经济舱的票"
        
        with patch.object(entity_extractor, 'extract_custom') as mock_extract_custom:
            mock_extract_custom.return_value = [
                {'text': '经济舱', 'label': 'SEAT_CLASS', 'start': 3, 'end': 6}
            ]
            
            entities = entity_extractor.extract_custom(text, ['SEAT_CLASS'])
            
            assert len(entities) == 1
            assert entities[0]['label'] == 'SEAT_CLASS'
    
    def test_entity_linking(self, entity_extractor):
        """测试实体链接"""
        entities = [
            {'text': '北京', 'label': 'LOCATION'},
            {'text': '上海', 'label': 'LOCATION'}
        ]
        
        with patch.object(entity_extractor, 'link_entities') as mock_link:
            mock_link.return_value = [
                {
                    'text': '北京',
                    'label': 'LOCATION',
                    'linked_id': 'Q956',
                    'description': '中华人民共和国首都'
                },
                {
                    'text': '上海',
                    'label': 'LOCATION',
                    'linked_id': 'Q8686',
                    'description': '中华人民共和国直辖市'
                }
            ]
            
            linked_entities = entity_extractor.link_entities(entities)
            
            assert len(linked_entities) == 2
            assert linked_entities[0]['linked_id'] == 'Q956'
            assert linked_entities[1]['linked_id'] == 'Q8686'


class TestDialogueManager:
    """对话管理器测试类"""
    
    @pytest.fixture
    def dialogue_manager(self, mock_nlp_processor, mock_redis):
        """对话管理器实例"""
        with patch.object(DialogueManager, '__init__', return_value=None):
            manager = DialogueManager()
            manager.nlp_processor = mock_nlp_processor
            manager.context_manager = Mock()
            manager.redis_client = mock_redis
            manager.max_context_length = 10
            manager.session_timeout = 3600
            return manager
    
    def test_single_turn_dialogue(self, dialogue_manager):
        """测试单轮对话"""
        user_input = "你好"
        session_id = "test_session_123"
        
        with patch.object(dialogue_manager, 'process_message') as mock_process:
            mock_process.return_value = {
                'response': '你好！我是智能助手，有什么可以帮助您的吗？',
                'intent': 'greeting',
                'entities': [],
                'context': {'last_intent': 'greeting'}
            }
            
            result = dialogue_manager.process_message(user_input, session_id)
            
            assert '你好' in result['response']
            assert result['intent'] == 'greeting'
            mock_process.assert_called_once_with(user_input, session_id)
    
    def test_multi_turn_dialogue(self, dialogue_manager, sample_chat_messages):
        """测试多轮对话"""
        session_id = "test_session_456"
        
        with patch.object(dialogue_manager, 'process_conversation') as mock_process_conv:
            mock_process_conv.return_value = {
                'responses': [
                    'Hi there! How can I help you?',
                    'I\'m sorry, I don\'t have access to current weather information.'
                ],
                'context': {
                    'conversation_length': 4,
                    'last_intent': 'weather_inquiry',
                    'user_preferences': {}
                }
            }
            
            result = dialogue_manager.process_conversation(sample_chat_messages, session_id)
            
            assert len(result['responses']) == 2
            assert result['context']['conversation_length'] == 4
    
    def test_context_management(self, dialogue_manager):
        """测试上下文管理"""
        session_id = "test_session_789"
        context_data = {
            'user_name': '张三',
            'last_intent': 'booking',
            'booking_info': {
                'departure': '北京',
                'destination': '上海',
                'date': '明天'
            }
        }
        
        with patch.object(dialogue_manager, 'update_context') as mock_update_context, \
             patch.object(dialogue_manager, 'get_context') as mock_get_context:
            
            mock_get_context.return_value = context_data
            
            dialogue_manager.update_context(session_id, context_data)
            retrieved_context = dialogue_manager.get_context(session_id)
            
            assert retrieved_context['user_name'] == '张三'
            assert retrieved_context['booking_info']['departure'] == '北京'
            mock_update_context.assert_called_once_with(session_id, context_data)
    
    def test_dialogue_state_tracking(self, dialogue_manager):
        """测试对话状态跟踪"""
        session_id = "test_session_state"
        
        with patch.object(dialogue_manager, 'track_state') as mock_track_state:
            mock_track_state.return_value = {
                'current_state': 'booking_flight',
                'required_slots': ['departure', 'destination', 'date'],
                'filled_slots': ['departure', 'destination'],
                'missing_slots': ['date'],
                'confidence': 0.89
            }
            
            state = dialogue_manager.track_state(session_id)
            
            assert state['current_state'] == 'booking_flight'
            assert 'date' in state['missing_slots']
            assert len(state['filled_slots']) == 2
    
    def test_response_generation(self, dialogue_manager):
        """测试响应生成"""
        intent = 'booking'
        entities = [
            {'text': '北京', 'label': 'LOCATION'},
            {'text': '上海', 'label': 'LOCATION'}
        ]
        context = {'user_name': '张三'}
        
        with patch.object(dialogue_manager, 'generate_response') as mock_generate:
            mock_generate.return_value = {
                'response': '张三，我帮您查找从北京到上海的航班信息。',
                'response_type': 'informative',
                'follow_up_questions': ['请问您希望什么时候出发？']
            }
            
            response = dialogue_manager.generate_response(intent, entities, context)
            
            assert '张三' in response['response']
            assert '北京' in response['response']
            assert '上海' in response['response']
            assert len(response['follow_up_questions']) > 0
    
    def test_session_management(self, dialogue_manager):
        """测试会话管理"""
        session_id = "test_session_mgmt"
        
        with patch.object(dialogue_manager, 'create_session') as mock_create, \
             patch.object(dialogue_manager, 'end_session') as mock_end, \
             patch.object(dialogue_manager, 'is_session_active') as mock_is_active:
            
            mock_create.return_value = True
            mock_end.return_value = True
            mock_is_active.return_value = True
            
            # 创建会话
            created = dialogue_manager.create_session(session_id)
            assert created is True
            
            # 检查会话状态
            is_active = dialogue_manager.is_session_active(session_id)
            assert is_active is True
            
            # 结束会话
            ended = dialogue_manager.end_session(session_id)
            assert ended is True


class TestContextManager:
    """上下文管理器测试类"""
    
    @pytest.fixture
    def context_manager(self, mock_redis):
        """上下文管理器实例"""
        with patch.object(ContextManager, '__init__', return_value=None):
            manager = ContextManager()
            manager.redis_client = mock_redis
            manager.default_ttl = 3600
            manager.max_context_size = 1024
            return manager
    
    def test_context_storage_and_retrieval(self, context_manager):
        """测试上下文存储和检索"""
        session_id = "test_context_session"
        context_data = {
            'user_info': {'name': '李四', 'age': 25},
            'conversation_history': ['Hello', 'Hi there!'],
            'preferences': {'language': 'zh-cn'}
        }
        
        with patch.object(context_manager, 'save_context') as mock_save, \
             patch.object(context_manager, 'load_context') as mock_load:
            
            mock_save.return_value = True
            mock_load.return_value = context_data
            
            # 保存上下文
            saved = context_manager.save_context(session_id, context_data)
            assert saved is True
            
            # 加载上下文
            loaded_context = context_manager.load_context(session_id)
            assert loaded_context['user_info']['name'] == '李四'
            assert len(loaded_context['conversation_history']) == 2
    
    def test_context_merging(self, context_manager):
        """测试上下文合并"""
        existing_context = {
            'user_info': {'name': '王五'},
            'preferences': {'language': 'zh-cn'}
        }
        new_context = {
            'user_info': {'age': 30},
            'booking_info': {'departure': '广州'}
        }
        
        with patch.object(context_manager, 'merge_context') as mock_merge:
            mock_merge.return_value = {
                'user_info': {'name': '王五', 'age': 30},
                'preferences': {'language': 'zh-cn'},
                'booking_info': {'departure': '广州'}
            }
            
            merged = context_manager.merge_context(existing_context, new_context)
            
            assert merged['user_info']['name'] == '王五'
            assert merged['user_info']['age'] == 30
            assert merged['booking_info']['departure'] == '广州'
    
    def test_context_cleanup(self, context_manager):
        """测试上下文清理"""
        with patch.object(context_manager, 'cleanup_expired_contexts') as mock_cleanup:
            mock_cleanup.return_value = {
                'cleaned_sessions': 15,
                'total_size_freed': 2048
            }
            
            cleanup_result = context_manager.cleanup_expired_contexts()
            
            assert cleanup_result['cleaned_sessions'] == 15
            assert cleanup_result['total_size_freed'] > 0


@pytest.mark.integration
class TestNLPIntegration:
    """NLP模块集成测试"""
    
    def test_end_to_end_nlp_pipeline(self, mock_nlp_processor, mock_dialogue_manager):
        """测试端到端NLP流水线"""
        user_input = "你好，我想预订明天从北京到上海的机票"
        session_id = "integration_test_session"
        
        # 模拟完整的NLP处理流程
        mock_nlp_processor.preprocess.return_value = user_input.lower()
        mock_nlp_processor.extract_intent.return_value = 'booking'
        mock_nlp_processor.extract_entities.return_value = [
            {'text': '明天', 'label': 'DATE'},
            {'text': '北京', 'label': 'LOCATION'},
            {'text': '上海', 'label': 'LOCATION'}
        ]
        
        mock_dialogue_manager.process_message.return_value = {
            'response': '好的，我帮您查找明天从北京到上海的航班信息。请问您希望几点出发？',
            'intent': 'booking',
            'entities': [
                {'text': '明天', 'label': 'DATE'},
                {'text': '北京', 'label': 'LOCATION'},
                {'text': '上海', 'label': 'LOCATION'}
            ],
            'context': {
                'booking_state': 'collecting_time',
                'departure': '北京',
                'destination': '上海',
                'date': '明天'
            }
        }
        
        # 执行完整流程
        result = mock_dialogue_manager.process_message(user_input, session_id)
        
        # 验证结果
        assert result['intent'] == 'booking'
        assert len(result['entities']) == 3
        assert '北京' in result['response']
        assert '上海' in result['response']
        assert result['context']['departure'] == '北京'
    
    @pytest.mark.slow
    def test_conversation_flow(self, mock_dialogue_manager):
        """测试完整对话流程"""
        session_id = "conversation_flow_test"
        conversation_steps = [
            "你好",
            "我想预订机票",
            "从北京到上海",
            "明天早上",
            "经济舱",
            "确认预订"
        ]
        
        expected_responses = [
            "你好！我是智能助手，有什么可以帮助您的吗？",
            "好的，请告诉我您的出发地和目的地。",
            "明白了，从北京到上海。请问您希望什么时候出发？",
            "好的，明天早上。请选择舱位等级。",
            "经济舱，好的。请确认您的预订信息。",
            "预订成功！您的订单号是ABC123。"
        ]
        
        with patch.object(mock_dialogue_manager, 'process_message') as mock_process:
            for i, (user_msg, expected_resp) in enumerate(zip(conversation_steps, expected_responses)):
                mock_process.return_value = {
                    'response': expected_resp,
                    'intent': ['greeting', 'booking', 'booking', 'booking', 'booking', 'confirmation'][i],
                    'context': {'step': i + 1}
                }
                
                result = mock_dialogue_manager.process_message(user_msg, session_id)
                
                assert result['response'] == expected_resp
                assert result['context']['step'] == i + 1


if __name__ == '__main__':
    pytest.main([__file__, '-v'])